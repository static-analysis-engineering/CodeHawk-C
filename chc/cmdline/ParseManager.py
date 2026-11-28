# ------------------------------------------------------------------------------
# CodeHawk C Analyzer
# Author: Henny Sipma
# ------------------------------------------------------------------------------
# The MIT License (MIT)
#
# Copyright (c) 2017-2020 Kestrel Technology LLC
# Copyright (c) 2020-2022 Henny B. Sipma
# Copyright (c) 2023-2026 Aarno Labs LLC
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
# ------------------------------------------------------------------------------

import os
import re
import sys
import subprocess
import shlex
import shutil

from pathlib import Path

import xml.etree.ElementTree as ET

from typing import Any, Dict, List, Optional, Tuple

from chc.util.Config import Config

import chc.util.fileutil as UF
from chc.util.loggingutil import chklogger
import chc.util.xmlutil as UX


class ParseManager(object):
    """Utility functions to support preprocessing and parsing source code.

    Naming conventions:

    - cfilename     base name of cfile analyzed (without extension)
    - cfilename_c   idem, with .c extension
    - projectpath   full-path in which cfilename_c resides (in case of a
                      single file analyzed) or in which the Makefile of
                      the project resides (in case of a multi-file project)
    - targetpath    full-path of directory in which results are saved
    - projectname   name under which results are saved

    Auxiliary names:

    - cchpath       full-path of analysis results (targetpath/projectname.cch)
    - cchname       base name of cchpath (projectname.cch)
    - cchtarname    projectname.cch.tar
    - cchtargzname  projectname.cch.tar.gz
    - cchtarfile    targetpath/projectname.cch.tar
    - cchtargzfile  targetpath/projectname.cch.tar.gz
    """

    def __init__(
            self,
            projectpath: str,
            projectname: str,
            targetpath: str,
            keep_system_includes: bool = False,
            posix: bool = False,
            verbose: bool = True,
            keepUnused: bool = False,
            tgtplatform: Optional[str] = None,
            preprocessed_path: str = "",
            contractpath: Optional[str] = None,
    ) -> None:
        """Initialize paths to code, results, and parser executable.

        Args:
            cpath: absolute path to toplevel C source directory
            tgtpath: absolute path to analysis directory
            sempathname: local name of semantics directory

        Effects:
            creates tgtpath and subdirectories if necessary.
        """
        self._projectpath = projectpath
        self._projectname = projectname
        self._targetpath = targetpath
        self._cchpath = UF.get_cchpath(self._targetpath, self._projectname)
        self._savedsourcepath = UF.get_savedsource_path(
            self._targetpath, self._projectname)
        self._analysisresultspath = UF.get_analysisresults_path(
            self._targetpath, self._projectname)
        self._keep_system_includes = keep_system_includes
        self._posix = posix
        self._keepUnused = keepUnused
        self._verbose = verbose
        # compile to 32 bit or 64 bit platform. If not given explicitly, the
        # platform is taken from the compile commands (if present), or
        # defaults to 64 bit. The platform used is recorded in
        # target_platform.json, from which the analyzer takes its wordsize.
        # accept the command-line form (m32, m64) as well as the compiler flag
        if tgtplatform is not None and not tgtplatform.startswith("-"):
            tgtplatform = "-" + tgtplatform
        if tgtplatform is not None and tgtplatform not in UF.PLATFORM_WORDSIZES:
            raise UF.CHCError(
                "Invalid target platform: "
                + tgtplatform
                + " (expected one of "
                + ", ".join(UF.PLATFORM_WORDSIZES)
                + ")")
        self._tgtplatform_explicit = tgtplatform is not None
        self._tgtplatform = "-m64" if tgtplatform is None else tgtplatform
        self._tgtplatform_source = (
            "command-line" if self._tgtplatform_explicit else "default")
        self._preprocessed_path = preprocessed_path
        # directory with companion specification files (foo.h -> foo.chk.h,
        # foo.c -> foo.c.chk.h),
        # mirroring the source tree; no companions if None or absent
        self._contractpath = (
            os.path.abspath(contractpath) if contractpath is not None else None)
        self.config = Config()

    @property
    def projectpath(self) -> str:
        return self._projectpath

    @property
    def targetpath(self) -> str:
        return self._targetpath

    @property
    def projectname(self) -> str:
        return self._projectname

    @property
    def cchpath(self) -> str:
        return self._cchpath

    @property
    def cchname(self) -> str:
        return os.path.basename(self.cchpath)

    @property
    def cchtarname(self) -> str:
        return self.cchname + ".tar"

    @property
    def cchtargzname(self) -> str:
        return self.cchtarname + ".gz"

    @property
    def cchtarfile(self) -> str:
        return os.path.join(self.targetpath, self.cchtarname)

    @property
    def cchtargzfile(self) -> str:
        return os.path.join(self.targetpath, self.cchtargzname)

    @property
    def savedsourcepath(self) -> str:
        return self._savedsourcepath

    @property
    def analysisresultspath(self) -> str:
        return self._analysisresultspath

    @property
    def tgtplatform(self) -> str:
        return self._tgtplatform

    @property
    def wordsize(self) -> int:
        """Word size of the target platform; also selects the parser's (CIL)
        machine model, so that sizeof and layouts match the preprocessing."""
        return UF.PLATFORM_WORDSIZES[self.tgtplatform]

    @property
    def keep_system_includes(self) -> bool:
        return self._keep_system_includes

    @property
    def posix(self) -> bool:
        return self._posix

    @property
    def verbose(self) -> bool:
        return self._verbose

    @property
    def keepUnused(self) -> bool:
        """If true keep variables parsed that are never used."""

        return self._keepUnused

    def remove_semantics(self) -> None:
        if os.path.isdir(self.cchpath):
            chklogger.logger.info(
                "Removing semantics directory %s", self.cchpath)
            shutil.rmtree(self.cchpath)
            if os.path.isfile(self.cchtargzfile):
                chklogger.logger.info(
                    "Removing semantics tar.gz %s", self.cchtargzfile)
                os.remove(self.cchtargzfile)

    def save_semantics(self) -> None:
        """Save the semantics directory as a tar.gz file."""

        chklogger.logger.info("change directory to %s", self.targetpath)
        cwd = os.getcwd()
        os.chdir(self.targetpath)
        if os.path.isfile(self.cchtarname):
            chklogger.logger.info("Remove tar file %s", self.cchtarname)
            os.remove(self.cchtarname)
        if os.path.isfile(self.cchtargzname):
            chklogger.logger.info("Remove tar.gz file %s", self.cchtargzname)
            os.remove(self.cchtargzname)
        tarcmd = ["tar", "cf", self.cchtarname, self.cchname]
        chklogger.logger.debug("tar command: %s", " ".join(tarcmd))
        if self.verbose:
            subprocess.call(tarcmd, stderr=subprocess.STDOUT)
        else:
            subprocess.call(
                tarcmd,
                stdout=open(os.devnull, "w"),
                stderr=subprocess.STDOUT,
            )
        gzipcmd = ["gzip", self.cchtarname]
        chklogger.logger.debug("gzip command: %s", " ".join(gzipcmd))
        if self.verbose:
            subprocess.call(gzipcmd, stderr=subprocess.STDOUT)
        else:
            subprocess.call(
                gzipcmd,
                stdout=open(os.devnull, "w"),
                stderr=subprocess.STDOUT,
            )
        os.chdir(cwd)

    def lookup_preprocessed_file(
            self,
            cfilename: str,
            copyfiles: bool = True
    ) -> Optional[str]:
        """Lookup the specified c file in the preprocessed_path directory."""
        if not self._preprocessed_path:
            return None
        ifilename = str(Path(cfilename).with_suffix('.i'))
        path = Path(self._preprocessed_path) / ifilename
        path = path.resolve()
        if not path.is_file():
            return None
        if copyfiles:
            tgtcfilename = os.path.join(
                self.savedsourcepath, self.normalize_filename(cfilename)
            )
            tgtifilename = os.path.join(
                self.savedsourcepath, self.normalize_filename(ifilename)
            )
            tgtcdir = os.path.dirname(tgtcfilename)
            if not os.path.isdir(tgtcdir):
                os.makedirs(tgtcdir)
            os.chdir(self.projectpath)
            if os.path.normpath(cfilename) != os.path.normpath(tgtcfilename):
                shutil.copy(cfilename, tgtcfilename)
                shutil.copy(ifilename, tgtifilename)
        return str(path)

    def preprocess_file_with_cc(
            self,
            cfilename: str,
            copyfiles: bool = True,
            moreoptions: List[str] = [],
            chloglevel: str = "WARNING"
    ) -> str:
        """Invoke C preprocessor on c source file.

        Args:
            cfilename: c source code filename relative to cpath
            moreoptions: list of additional options to be given to the
                           preprocessor

        Effects:
            invokes the C preprocessor on the c source file and optionally
            copies the original source file and the generated .i file to the
            tgtpath/sourcefiles directory.
        """
        saved_ifilename = self.lookup_preprocessed_file(cfilename, copyfiles)
        if saved_ifilename:
            return saved_ifilename

        chklogger.logger.info("Preprocess file with cc: %s", cfilename)
        cwd = os.getcwd()
        mac = self.config.platform == "mac"
        ifilename = cfilename[:-1] + "i"
        macoptions = [
            "-U___BLOCKS___", "-D_DARWIN_C_SOURCE", "-D_FORTIFY_SOURCE=0"]
        cmd = [
            "cc",
            "-fno-inline",
            "-fno-builtin",
            "-E",
            "-g",
            self.tgtplatform,
            "-o",
            ifilename,
            cfilename,
        ]
        if mac:
            cmd = cmd[:1] + macoptions + cmd[1:]
        cmd = cmd[:1] + moreoptions + cmd[1:]
        chklogger.logger.info("Changing directory to %s", self.projectpath)
        os.chdir(self.projectpath)
        if self.verbose:
            chklogger.logger.info("Preprocess file: " + str(cmd))
            p = subprocess.call(
                cmd, cwd=self.projectpath, stderr=subprocess.STDOUT)
            if p != 0:
                chklogger.logger.warning("Result of preprocessing: " + str(p))
        else:
            chklogger.logger.info("Preprocess file: " + str(cmd))
            subprocess.call(
                cmd,
                cwd=self.projectpath,
                stdout=open(os.devnull, "w"),
                stderr=subprocess.STDOUT,
            )
        if os.path.isfile(os.path.join(self.projectpath, ifilename)):
            self.append_companions(cfilename, ifilename, cmd, self.projectpath)
        if copyfiles:
            tgtcfilename = os.path.join(self.savedsourcepath, cfilename)
            tgtifilename = os.path.join(self.savedsourcepath, ifilename)
            if not os.path.isdir(os.path.dirname(tgtcfilename)):
                os.makedirs(os.path.dirname(tgtcfilename))
            if cfilename != tgtcfilename:
                chklogger.logger.info("Copy %s to %s", cfilename, tgtcfilename)
                shutil.copy(cfilename, tgtcfilename)
                chklogger.logger.info("Copy %s to %s", ifilename, tgtifilename)
                shutil.copy(ifilename, tgtifilename)
        os.chdir(cwd)
        return ifilename

    def get_file_length(self, fname: str) -> int:
        """Return the number of lines in named file."""
        with open(fname, 'rb') as f:
            return sum(1 for _ in f)

    def normalize_filename(self, filename: str) -> str:
        """Make filename relative to project directory (if in project
        directory)."""

        filename = os.path.normpath(filename)
        if self.is_in_project(filename):
            return os.path.relpath(
                os.path.abspath(filename), os.path.abspath(self.projectpath))
        else:
            return filename

    def is_in_project(self, filename: str) -> bool:
        """Return true if filename is in the project directory (or one of
        its subdirectories).

        Compares whole path components: /a/build is not a prefix of
        /a/buildfile.c, nor of /a/file.c.
        """
        projectpath = os.path.abspath(self.projectpath)
        filename = os.path.abspath(filename)
        return os.path.commonpath([projectpath, filename]) == projectpath

    def check_files_in_project(
            self, compilecommands: List[Dict[str, Any]]) -> None:
        """Raise an error if a C source file in the compile commands is
        outside the project directory.

        The parser names its results by the path of the source file relative
        to the project directory, and so requires each source file to be in
        that directory. This fails, e.g., for a CMake out-of-source build
        when compile_commands.json is taken from the build directory and
        the sources are in its parent.
        """
        outside: List[str] = []
        for c in compilecommands:
            cfilename = os.path.normpath(
                os.path.join(c["directory"], c["file"]))
            if (cfilename.endswith(".c")
                    and not self.is_in_project(cfilename)
                    and cfilename not in outside):
                outside.append(cfilename)
        if len(outside) > 0:
            maxshown = 10
            lines: List[str] = []
            lines.append(
                str(len(outside))
                + " source file(s) in compile_commands.json are not in the "
                + "project directory "
                + self.projectpath
                + ":")
            for f in outside[:maxshown]:
                lines.append("  " + f)
            if len(outside) > maxshown:
                lines.append(
                    "  ... and " + str(len(outside) - maxshown) + " more")
            lines.append(
                "The project directory must be a common ancestor directory "
                + "of all source files.")
            lines.append(
                "Use such a directory (e.g., the source root of an "
                + "out-of-source CMake build) as project directory, and pass "
                + "the compile commands file with --compile-commands (or "
                + "copy it to that directory).")
            raise UF.CHCError("\n".join(lines))

    def has_platform(self, cmd: List[str]) -> bool:
        return ("-m32" in cmd) or ("-m64" in cmd)

    def get_platform_index(self, cmd: List[str]) -> int:
        if "-m32" in cmd:
            return cmd.index("-m32")
        elif "-m64" in cmd:
            return cmd.index("-m64")
        else:
            return -1

    def command_tokens(self, ccommand: Dict[str, Any]) -> List[str]:
        if "arguments" in ccommand:
            return ccommand["arguments"]
        return shlex.split(ccommand["command"], self.posix)

    def determine_platform(
            self, compilecommands: List[Dict[str, Any]]) -> None:
        """Set the target platform from the compile commands.

        An explicitly given platform takes precedence (commands with a
        different flag are overridden, as before). Otherwise, the commands
        must agree: either all specify the same -m32/-m64 flag, or none
        does (in which case the default -m64 is used). A mix is an error,
        because a single machine model is used for the whole analysis.
        """
        found: Dict[str, int] = {}
        for c in compilecommands:
            cmd = self.command_tokens(c)
            index = self.get_platform_index(cmd)
            key = cmd[index] if index >= 0 else "none"
            found[key] = found.get(key, 0) + 1

        summary = ", ".join(k + ": " + str(v) for (k, v) in sorted(found.items()))
        chklogger.logger.info("Platform flags in compile commands: %s", summary)

        if self._tgtplatform_explicit:
            if any(k != self.tgtplatform for k in found):
                chklogger.logger.warning(
                    "Target platform %s overrides compile commands (%s)",
                    self.tgtplatform, summary)
            return

        if len(found) > 1:
            raise UF.CHCError(
                "Compile commands use inconsistent target platforms ("
                + summary
                + "); specify the target platform explicitly")

        if len(found) == 1:
            key = next(iter(found))
            if key != "none":
                self._tgtplatform = key
                self._tgtplatform_source = "compile_commands"

    def save_target_platform(self) -> None:
        UF.save_target_platform(
            self.targetpath,
            self.projectname,
            self.tgtplatform,
            self._tgtplatform_source)

    def set_platform(self, cmd: List[str]) -> None:
        index = self.get_platform_index(cmd)
        if index >= 0:
            platform = cmd[index]
            if platform == self.tgtplatform:
                return
            else:
                cmd[index] = self.tgtplatform
        else:
            cmd.append(self.tgtplatform)

    def preprocess(
            self,
            ccommand: Dict[str, Any],
            copyfiles: bool = True) -> Tuple[Optional[str], Optional[str]]:
        """Modify and replay compile_commands.json file produced by bear."""

        if self.verbose:
            print("\n\n" + ("=" * 80))
        if self.verbose:
            print("***** " + str(ccommand["file"]) + " *****")
        if self.verbose:
            print("=" * 80)
        if self.verbose:
            for p in ccommand:
                print(str(p) + ": " + str(ccommand[p]))
        if "arguments" in ccommand:
            command: List[str] = ccommand["arguments"]
        else:
            command = shlex.split(ccommand["command"], self.posix)
        ecommand = command[:]
        cfilename: str = os.path.join(ccommand["directory"], ccommand["file"])
        if cfilename.endswith(".c"):
            saved_ifilename = self.lookup_preprocessed_file(cfilename, copyfiles)
            if saved_ifilename:
                return (cfilename, saved_ifilename)

            ifilename = cfilename[:-1] + "i"
            try:
                outputflagindex = command.index("-o")
                ecommand[outputflagindex + 1] = ifilename
            except ValueError:
                ecommand.append("-o")
                ecommand.append(ifilename)
            try:
                ecommand.remove("-O2")
            except BaseException:
                pass
            ecommand.append("-g")
            ecommand.append("-E")
            ecommand.append("-fno-stack-protector")
            ecommand.append("-fno-inline")
            ecommand.append("-fno-builtin")
            ecommand.append("-fno-asm")
            self.set_platform(ecommand)

            # issue modified command to produce i files
            if self.verbose:
                print("\nIssue command: " + str(ecommand) + "\n")
                resultcode = subprocess.call(
                    ecommand,
                    cwd=ccommand["directory"],
                    stderr=subprocess.STDOUT
                )
                print("result: " + str(resultcode))
            else:
                subprocess.call(
                    ecommand,
                    cwd=ccommand["directory"],
                    stdout=open(os.devnull, "w"),
                    stderr=subprocess.STDOUT,
                )

            # issue original command
            if self.verbose:
                print("\nIssue original command: " + str(command) + "\n")
                resultcode = subprocess.call(
                    command, cwd=ccommand["directory"], stderr=subprocess.STDOUT
                )
                print("result: " + str(resultcode))
            else:
                subprocess.call(
                    command,
                    cwd=ccommand["directory"],
                    stdout=open(os.devnull, "w"),
                    stderr=subprocess.STDOUT,
                )

            if copyfiles:
                tgtcfilename = os.path.join(
                    self.savedsourcepath, self.normalize_filename(cfilename)
                )
                tgtifilename = os.path.join(
                    self.savedsourcepath, self.normalize_filename(ifilename)
                )
                tgtcdir = os.path.dirname(tgtcfilename)
                if not os.path.isdir(tgtcdir):
                    os.makedirs(tgtcdir)
                os.chdir(self.projectpath)
                if os.path.normpath(cfilename) != os.path.normpath(tgtcfilename):
                    shutil.copy(cfilename, tgtcfilename)
                    shutil.copy(ifilename, tgtifilename)
            return (cfilename, ifilename)
        else:
            print("\nCCWarning: Filename not recognized: " + cfilename)
            return (None, None)

    # ------------------------------------------------------------ companions
    #
    # A companion holds attributed redeclarations (contracts) of functions.
    # The companion of a header (foo.h -> foo.chk.h) is the interface
    # contract of the functions declared (or defined, e.g., static inline
    # accessors) in that header: it is appended both to the files that
    # define these functions (guarantee) and to their clients (assumption).
    # The companion of a source file (foo.c -> foo.c.chk.h) holds the
    # module-internal contracts (static functions, functions not exported
    # through a header). The companions live under the contract path,
    # mirroring the source tree:
    #   <projectpath>/src/foo.h  ->  <contractpath>/src/foo.chk.h
    #   <projectpath>/src/foo.c  ->  <contractpath>/src/foo.c.chk.h
    # The parse step appends to foo.i, after a marker line: the companions
    # of all project headers included by foo.c (in order of first inclusion,
    # read from the line markers in foo.i), then foo.c.chk.h. Each companion
    # is preprocessed separately with the -I/-D/-U/-std/platform options of
    # the compile command; it does not see the macros defined in the
    # project sources, and must not include project headers (these are
    # already in foo.i).

    COMPANION_MARKER = (
        "/* ==== chkc companion specifications (appended by the parse "
        + "step) ==== */")

    LINE_MARKER = re.compile(r'^#\s*(?:line\s+)?\d+\s+"([^"]*)"')

    def companion_file(self, srcfilename: str) -> Optional[str]:
        """Return the companion file name for a source or header file in
        the project, if a contract path is set (the file may not exist)."""

        if self._contractpath is None:
            return None
        if not self.is_in_project(srcfilename):
            return None
        relname = os.path.relpath(
            os.path.abspath(srcfilename), os.path.abspath(self.projectpath))
        (base, ext) = os.path.splitext(relname)
        if ext == ".h":
            # foo.h -> foo.chk.h (interface contract)
            return os.path.join(self._contractpath, base + ".chk.h")
        else:
            # foo.c -> foo.c.chk.h (module-internal contracts; distinct
            # from the companion of foo.h)
            return os.path.join(self._contractpath, relname + ".chk.h")

    def included_project_headers(self, ifilename: str, cwd: str) -> List[str]:
        """Return the project headers named in the line markers of a
        preprocessed file, in order of first occurrence."""

        result: List[str] = []
        with open(ifilename, "r", errors="replace") as fp:
            for line in fp:
                if line.startswith(self.COMPANION_MARKER):
                    break
                m = self.LINE_MARKER.match(line)
                if m is None:
                    continue
                name = m.group(1)
                if not name.endswith(".h"):
                    continue
                name = os.path.normpath(os.path.join(cwd, name))
                if name in result:
                    continue
                if self.is_in_project(name):
                    result.append(name)
        return result

    def companion_preprocess_options(self, command: List[str]) -> List[str]:
        """Return the options of a compile command that the preprocessing
        of a companion needs: include paths, macro (un)definitions,
        language standard, and the target platform."""

        result: List[str] = []
        withargument = ["-I", "-D", "-U", "-isystem", "-iquote", "-idirafter"]
        i = 1
        while i < len(command):
            tok = command[i]
            if tok in withargument and i + 1 < len(command):
                result.extend([tok, command[i + 1]])
                i += 2
                continue
            if (any(tok.startswith(p) for p in ["-I", "-D", "-U"])
                    or tok.startswith("-std=")):
                result.append(tok)
            i += 1
        result.append(self.tgtplatform)
        return result

    def preprocess_companion(
            self, companion: str, compiler: str, options: List[str], cwd: str
    ) -> str:
        """Preprocess a companion file; return the preprocessed text."""

        cmd = [compiler, "-E", "-g", "-x", "c"] + options + [companion]
        chklogger.logger.info("Preprocess companion: %s", " ".join(cmd))
        result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
        if result.returncode != 0:
            raise UF.CHCError(
                "Error in preprocessing companion "
                + companion
                + ":\n"
                + result.stderr)
        return result.stdout

    def append_companions(
            self,
            cfilename: str,
            ifilename: str,
            command: List[str],
            cwd: str) -> List[str]:
        """Append the companions of cfilename and of the project headers it
        includes to ifilename; return the companions appended.

        Any companion section appended earlier is removed first, so the
        operation can be repeated on the same preprocessed file."""

        if self._contractpath is None or not os.path.isdir(self._contractpath):
            return []
        cfilename = os.path.normpath(os.path.join(cwd, cfilename))
        ifilename = os.path.normpath(os.path.join(cwd, ifilename))

        candidates: List[str] = []
        for h in self.included_project_headers(ifilename, cwd):
            hc = self.companion_file(h)
            if hc is not None:
                candidates.append(hc)
        cc = self.companion_file(cfilename)
        if cc is not None:
            candidates.append(cc)
        companions = [c for c in candidates if os.path.isfile(c)]

        with open(ifilename, "r", errors="replace") as fp:
            text = fp.read()
        original = text
        index = text.find(self.COMPANION_MARKER)
        if index >= 0:
            text = text[:index]

        if len(companions) > 0:
            compiler = command[0] if len(command) > 0 else "cc"
            options = self.companion_preprocess_options(command)
            if not text.endswith("\n"):
                text += "\n"
            text += self.COMPANION_MARKER + "\n"
            for c in companions:
                text += self.preprocess_companion(c, compiler, options, cwd)
                if not text.endswith("\n"):
                    text += "\n"
            chklogger.logger.info(
                "Companions appended to %s: %s", ifilename, ", ".join(companions))
            print(
                "Companions for "
                + self.normalize_filename(cfilename)
                + ": "
                + ", ".join(os.path.relpath(c, self._contractpath)
                            for c in companions))

        if text != original:
            with open(ifilename, "w") as fp:
                fp.write(text)
        return companions

    def parse_with_ccommands(
            self,
            compilecommands: List[Dict[str, Any]],
            copyfiles: bool = True,
            compilecommandsfile: Optional[str] = None) -> int:
        """Preprocess and call C parser to produce xml semantics files.

        compilecommandsfile is the file the compile commands were read from;
        it is saved with the results as compile_commands.json (default:
        compile_commands.json in the project directory).
        """

        exitcode = 0

        self.check_files_in_project(compilecommands)
        self.determine_platform(compilecommands)
        self.save_target_platform()

        cfiles: Dict[str, int] = {}
        targetfiles = TargetFiles()
        for c in compilecommands:
            (cfilename, ifilename) = self.preprocess(c, copyfiles)
            if cfilename is None:
                continue
            if ifilename is None:
                continue
            companions = self.append_companions(
                cfilename, ifilename, self.command_tokens(c), c["directory"])
            if len(companions) > 0 and copyfiles:
                savedifilename = os.path.join(
                    self.savedsourcepath, self.normalize_filename(ifilename))
                if (os.path.isfile(savedifilename)
                        and os.path.normpath(savedifilename)
                        != os.path.normpath(os.path.abspath(ifilename))):
                    shutil.copy(ifilename, savedifilename)
            cfilename = os.path.abspath(cfilename)
            ifilename = os.path.abspath(ifilename)
            command = [
                self.config.cparser,
                "-projectpath",
                self.projectpath,
                "-targetdirectory",
                self.analysisresultspath,
                "-wordsize",
                str(self.wordsize)
            ]
            if self.keep_system_includes:
                command.append("-keep_system_includes")
            if self.keepUnused:
                command.append("-keepUnused")
            command.append(ifilename)
            cfilelen = self.get_file_length(cfilename)
            cfiles[cfilename] = cfilelen
            if self.verbose:
                print("\nRun the parser: " + str(command) + "\n")
            sys.stdout.flush()
            if self.verbose:
                returncode = subprocess.call(command)
                print("\n" + ("-" * 80) + "\n\n")
            else:
                returncode = subprocess.call(command, stdout=open(os.devnull, "w"))

            if returncode == 1:
                print("\n" + ("*" * 80))
                print("Parsing error in " + cfilename)
                print("*" * 80)
                exitcode = 1
                break

        if self.verbose:
            print("\n\nCollect c files")
        for n in cfiles:
            n = os.path.abspath(n)
            name = self.normalize_filename(n)
            if self.verbose:
                print("   Add " + name + " (" + str(cfiles[n]) + " lines)")
            targetfiles.add_file(name)
        targetfiles.save_xml_file(self.analysisresultspath)
        linecount = sum(cfiles[n] for n in cfiles)
        if self.verbose:
            print(
                "\nTotal "
                + str(len(cfiles))
                + " files ("
                + str(linecount)
                + " lines)"
            )
        os.chdir(self.projectpath)
        if compilecommandsfile is None:
            compilecommandsfile = "compile_commands.json"
        # saved under the standard name, whatever the name of the file used
        shutil.copy(
            compilecommandsfile,
            os.path.join(self.savedsourcepath, "compile_commands.json"))
        return exitcode

    def parse_ifiles(self, copyfiles: bool = True) -> None:
        """Run the CodeHawk C parser on all .i files in the directory."""

        chklogger.logger.info("Change directory to %s", self.projectpath)
        os.chdir(self.projectpath)
        targetfiles = TargetFiles()
        for d, dnames, fnames in os.walk(self.projectpath):
            for fname in fnames:
                if fname.endswith(".i"):
                    self.parse_ifile(fname)
                    basename = fname[:-2]
                    cfile = basename + ".c"
                    targetfiles.add_file(self.normalize_filename(cfile))
        targetfiles.save_xml_file(self.analysisresultspath)

    def parse_cfiles(self, copyfiles: bool = True) -> None:
        """Preprocess and run the CodeHawk C parser on all .c
        files in the directory."""

        os.chdir(self.projectpath)
        targetfiles = TargetFiles()
        for d, dnames, fnames in os.walk(self.projectpath):
            for fname in fnames:
                if fname.endswith(".c"):
                    fname = self.normalize_filename(os.path.join(d, fname))
                    if fname.startswith("semantics"):
                        continue
                    ifilename = self.preprocess_file_with_cc(fname, copyfiles)
                    self.parse_ifile(ifilename)
                    targetfiles.add_file(self.normalize_filename(fname))
        targetfiles.save_xml_file(self.analysisresultspath)

    def parse_ifile(self, ifilename: str, chloglevel: str = "WARNING") -> int:
        """Invoke the CodeHawk C parser frontend on preprocessed source file

        Args:
            ifilename: preprocessed source code filename relative to cpath

        Effects:
            invokes the parser frontend to produce an xml representation
            of the semantics of the file
        """

        ifilename = os.path.join(self.projectpath, ifilename)
        self.save_target_platform()
        cmd = [
            self.config.cparser,
            "-projectpath",
            self.projectpath,
            "-targetdirectory",
            self.analysisresultspath,
            "-wordsize",
            str(self.wordsize),
        ]
        if not self.keep_system_includes:
            cmd.append("-keep_system_includes")
        cmd.extend(["-loglevel", chloglevel])
        if self.keepUnused:
            cmd.append("-keepUnused")
        cmd.append(ifilename)
        chklogger.logger.info("Parse file: %s", str(cmd))
        if self.verbose:
            p = subprocess.call(cmd, stderr=subprocess.STDOUT)
        else:
            p = subprocess.call(
                cmd, stdout=open(os.devnull, "w"), stderr=subprocess.STDOUT)
        sys.stdout.flush()
        return p

    def initialize_paths(self) -> None:
        """Create directories for the target path."""
        if not os.path.isdir(self.cchpath):
            chklogger.logger.info("Make directory %s", self.cchpath)
            os.mkdir(self.cchpath)
        if not os.path.isdir(self.analysisresultspath):
            chklogger.logger.info("Make directory %s", self.analysisresultspath)
            os.mkdir(self.analysisresultspath)
        if not os.path.isdir(self.savedsourcepath):
            chklogger.logger.info("Make directory %s", self.savedsourcepath)
            os.mkdir(self.savedsourcepath)


class TargetFiles:

    def __init__(self) -> None:
        self.files: Dict[str, int] = {}   # filename -> file length

    def add_file(self, fname: str) -> None:
        self.files.setdefault(fname, len(self.files))

    def save_xml_file(self, tgtpath: str) -> None:
        tgtroot = UX.get_xml_header("target_files", "c-files")
        cfilesnode = ET.Element("c-files")
        tgtroot.append(cfilesnode)
        for name in sorted(self.files):
            xcfile = ET.Element("c-file")
            xcfile.set("name", name)
            xcfile.set("id", str(self.files[name]))
            cfilesnode.append(xcfile)
        cfilesnode.set("file-count", str(len(self.files)))
        tgtfilename = os.path.join(tgtpath, "target_files.xml")
        with open(tgtfilename, "w") as fp:
            fp.write(UX.doc_to_pretty(ET.ElementTree(tgtroot)))


if __name__ == "__main__":

    # preprocess and parse single files with cc
    thisdir = os.path.dirname(os.path.abspath(__file__))
    topdir = os.path.dirname(os.path.dirname(thisdir))
    testsdir = os.path.join(topdir, "tests")
    kendradir = os.path.join(testsdir, "kendra")
    id115dir = os.path.join(kendradir, "id115Q")
    pm = ParseManager(id115dir, "kendra115", id115dir)
    pm.initialize_paths()
    for f in ["id115.c", "id116.c", "id117.c", "id118.c"]:
        ifilename = pm.preprocess_file_with_cc(f)
        pm.parse_ifile(ifilename)
