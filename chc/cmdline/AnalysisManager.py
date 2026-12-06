# ------------------------------------------------------------------------------
# CodeHawk C Analyzer
# Author: Henny Sipma
# ------------------------------------------------------------------------------
# The MIT License (MIT)
#
# Copyright (c) 2017-2020 Kestrel Technology LLC
# Copyright (c) 2020-2022 Henny Sipma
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

import multiprocessing

import subprocess
import os
import shutil
import sys

from typing import List, Optional, Tuple, TYPE_CHECKING

from chc.util.Config import Config
import chc.util.fileutil as UF
from chc.util.loggingutil import chklogger


if TYPE_CHECKING:
    from chc.app.CApplication import CApplication
    from chc.app.CFile import CFile


def print_status(m: str) -> None:
    sys.stderr.write(m + "\n")


def run_analyzer_quiet(cmd: List[str], cwd: str) -> int:
    """Run the ocaml analyzer without showing its output, except on failure.

    On failure the last lines of the output are shown: they contain the
    reason (e.g., a wordsize that does not match the parse).
    """
    p = subprocess.run(
        cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode != 0:
        output = p.stdout.decode("utf-8", errors="replace").rstrip()
        tail = output.splitlines()[-5:]
        if tail:
            print_status("\n".join(tail))
    return p.returncode


VALID_WORDSIZES = [16, 32, 64]

# Parse results without a target_platform.json record were produced by a
# parser that always preprocessed with -m64.
LEGACY_PARSE_WORDSIZE = 64


def resolve_wordsize(capp: "CApplication", wordsize: Optional[int]) -> int:
    """Return the wordsize to pass to the analyzer.

    The analyzer must use the machine model the source was parsed for:
    sizeof values and type layouts are fixed by the parser, and a smaller
    wordsize in the analyzer yields type ranges (e.g., for unsigned long or
    size_t) that are too narrow, which is unsound.
    """
    if wordsize == 0:
        wordsize = None
    if wordsize is not None and wordsize not in VALID_WORDSIZES:
        raise UF.CHCError(
            "Invalid wordsize: " + str(wordsize)
            + " (expected one of "
            + ", ".join(str(w) for w in VALID_WORDSIZES) + ")")
    recorded = capp.target_wordsize
    if recorded is None:
        if wordsize is None:
            chklogger.logger.warning(
                "No target platform recorded at parse time; "
                + "using wordsize %d (parse default)", LEGACY_PARSE_WORDSIZE)
            return LEGACY_PARSE_WORDSIZE
        if wordsize != LEGACY_PARSE_WORDSIZE:
            chklogger.logger.warning(
                "No target platform recorded at parse time; wordsize %d "
                + "may not match the parse (default -m64)", wordsize)
        return wordsize
    if wordsize is not None and wordsize != recorded:
        raise UF.CHCError(
            "Wordsize "
            + str(wordsize)
            + " does not match the wordsize "
            + str(recorded)
            + " the source was parsed for; reparse with the intended "
            + "target platform")
    return recorded


class AnalysisManager:
    """Provide the interface to the codehawk (ocaml) analyzer."""

    def __init__(
            self,
            capp: "CApplication",
            wordsize: Optional[int] = None,
            unreachability: bool = False,
            thirdpartysummaries: List[str] = [],
            keep_system_includes: bool = False,
            verbose: bool = False,
            disable_timing: bool = False,
            collectdiagnostics: bool = False,
            strict_aliasing: bool = True
    ) -> None:
        """Initialize the analyzer location and target file location.

        Args:
            capp (CApplication): application entry point

        Keyword args:
            wordsize (int): architecture wordsize (16, 32, 64); must agree with
                            the wordsize recorded at parse time (default:
                            the recorded wordsize)
            unreachability (bool): use unreachability as justification to discharge
                                   (default False)
            thirdpartysummaries (string list): names of function summary jars
            strict_aliasing (bool): rely on the effective-type rule (C11 6.5p7)
                                    in deciding which locations a write may
                                    change (default True); False for code
                                    compiled with -fno-strict-aliasing
            verbose (bool): display analyzer output (default True)
            nofilter (bool): don't remove functions with absolute filename (default True)
        """

        self._capp = capp
        self._config = Config()
        self._keep_system_includes = keep_system_includes
        self.wordsize = resolve_wordsize(capp, wordsize)
        self.thirdpartysummaries = thirdpartysummaries
        self.unreachability = unreachability
        self.verbose = verbose
        self.disable_timing = disable_timing
        self._collectdiagnostics = collectdiagnostics
        self.strict_aliasing = strict_aliasing
        self._save_analysis_settings()
        # analyzer failures in parallel runs: (phase, file name); a worker
        # process that fails exits without stopping the analysis, so failures
        # are collected here and reported by the caller
        self._failures: List[Tuple[str, str]] = []

    def _save_analysis_settings(self) -> None:
        """Record the settings the analysis results depend on."""
        try:
            path = UF.get_analysisresults_path(
                self.capp.targetpath, self.capp.projectname)
            if os.path.isdir(path):
                UF.save_analysis_settings(
                    self.capp.targetpath,
                    self.capp.projectname,
                    {"strict-aliasing": self.strict_aliasing})
        except (OSError, UF.CHCError) as e:
            chklogger.logger.warning(
                "Analysis settings not saved: %s", str(e))

    @property
    def capp(self) -> "CApplication":
        return self._capp

    @property
    def failures(self) -> List[Tuple[str, str]]:
        """Phases and files on which the analyzer failed in a parallel run."""
        return self._failures

    def has_failures(self) -> bool:
        return len(self._failures) > 0

    def _record_failures(self, phase: str, files: List[str]) -> None:
        for f in files:
            chklogger.logger.error("Analyzer failed in %s on %s", phase, f)
            self._failures.append((phase, f))

    def failures_report(self) -> str:
        """Report of the analyzer failures: the analysis results of these
        files are incomplete."""
        lines: List[str] = []
        files = sorted(set(f for (_, f) in self._failures))
        lines.append("*" * 80)
        lines.append(
            "ANALYZER FAILURES: the analysis results of "
            + str(len(files)) + " file(s) are incomplete")
        lines.append("*" * 80)
        for f in files:
            phases = [ph for (ph, ff) in self._failures if ff == f]
            lines.append("  " + f + ": " + ", ".join(phases))
        lines.append(
            "The failure logs are in the logfiles directory of each file.")
        lines.append("*" * 80)
        return "\n".join(lines)

    @property
    def keep_system_includes(self) -> bool:
        return self._keep_system_includes

    @property
    def collect_diagnostics(self) -> bool:
        return self._collectdiagnostics

    @property
    def contractpath(self) -> Optional[str]:
        return self.capp.contractpath

    @property
    def config(self) -> Config:
        return self._config

    @property
    def chsummaries(self) -> str:
        return self.config.summaries

    @property
    def canalyzer(self) -> str:
        return self.config.canalyzer

    @property
    def projectpath(self) -> str:
        return self.capp.projectpath

    @property
    def targetpath(self) -> str:
        return self.capp.targetpath

    @property
    def projectname(self) -> str:
        return self.capp.projectname

    def reset(self) -> None:
        """Remove all file- and function-level files produced by the analysis."""

        def remove(f: str) -> None:
            if os.path.isfile(f):
                os.remove(f)

        for fi in self.capp.cfiles:
            for fn in fi.get_functions():
                fnargs: Tuple[str, str, Optional[str], str, str] = (
                    fn.targetpath, fn.projectname, fn.cfilepath, fn.cfilename, fn.name)
                remove(UF.get_api_filename(*fnargs))
                remove(UF.get_ppo_filename(*fnargs))
                remove(UF.get_spo_filename(*fnargs))
                remove(UF.get_pod_filename(*fnargs))
                remove(UF.get_invs_filename(*fnargs))
                remove(UF.get_vars_filename(*fnargs))
            fiargs: Tuple[str, str, Optional[str], str] = (
                fi.targetpath, fi.projectname, fi.cfilepath, fi.cfilename)
            remove(UF.get_cfile_contexttablename(*fiargs))
            remove(UF.get_cfile_predicate_dictionaryname(*fiargs))
            remove(UF.get_cfile_interface_dictionaryname(*fiargs))
            remove(UF.get_cfile_assignment_dictionaryname(*fiargs))
            remove(UF.get_cxreffile_filename(*fiargs))

        remove(UF.get_global_definitions_filename(
            self.capp.targetpath, self.capp.projectname))

    def reset_logfiles(self) -> None:
        """Remove all log files from semantics directory."""

        def remove(f: str) -> None:
            if os.path.isfile(f):
                os.remove(f)

        for fi in self.capp.cfiles:
            fiargs: Tuple[str, str, Optional[str], str] = (
                fi.targetpath, fi.projectname, fi.cfilepath, fi.cfilename)
            for kind in [
                    "gencheck.chlog", "gencheck.infolog", "gencheck.errorlog",
                    "primary.chlog", "primary.infolog", "primary.errorlog"]:
                fkargs = fiargs + (kind, )
                remove(UF.get_cfile_logfile_name(*fkargs))

    def reset_tables(self, cfile: "CFile") -> None:
        """Reload dictionaries from file (to get updated data from analyzer)."""

        cfilename = cfile.name
        chklogger.logger.debug("Reset tables for %s", cfilename)
        cfile.reinitialize_tables()
        cfile.reload_ppos()
        cfile.reload_spos()

    def _execute_cmd(self, CMD: List[str]) -> None:
        try:
            print_status(", ".join(CMD))
            result = subprocess.check_output(CMD)
            print(result.decode("utf-8"))
        except subprocess.CalledProcessError as args:
            print(str(args.output))
            print(args)
            exit(1)

    def _create_file_primary_proofobligations_cmd_partial(
            self, po_cmd="undefined-behavior-primary"
    ) -> List[str]:
        cmd: List[str] = [
            self.canalyzer, "-summaries", self.chsummaries, "-command", po_cmd]
        if not (self.thirdpartysummaries is None):
            for s in self.thirdpartysummaries:
                cmd.extend(["-summaries", s])
        if not (self.contractpath is None):
            cmd.extend(["-contractpath", self.contractpath])
        cmd.extend(["-projectname", self.capp.projectname])

        if self.keep_system_includes:
            cmd.append("-keep_system_includes")
        cmd.extend(["-wordsize", str(self.wordsize)])
        if self.collect_diagnostics:
            cmd.append("-diagnostics")
        cmd.append(self.targetpath)
        cmd.append("-cfilename")
        return cmd

    def create_file_primary_proofobligations(
            self,
            cfilename: str,
            cfilepath: Optional[str] = None,
            po_cmd: str = "undefined-behavior-primary",
            return_status: bool = False,
            chloglevel: str = "WARNING"
    ) -> int:
        """Call analyzer to create primary proof obligations for a single file.

        If return_status is False this method exits with 1 if the call to the
        ocaml analyzer fails. If return_status is True this method always returns
        the return status of the ocaml analyzer to the caller. The latter is
        typically used for the regression tests, such that subsequent tests will
        still be run.
        """

        chklogger.logger.info(
            "Create primiary proof obligations for file %s with path %s",
            cfilename, ("none" if cfilepath is None else cfilepath))
        try:
            cmd = self._create_file_primary_proofobligations_cmd_partial(
                po_cmd=po_cmd)
            cmd.append(cfilename)
            if cfilepath is not None:
                cmd.extend(["-cfilepath", cfilepath])
            cmd.extend(["-loglevel", chloglevel])
            chklogger.logger.info(
                "Ocaml analyzer is called with %s", str(cmd))
            if self.verbose:
                print_status(str(cmd))
                result = subprocess.call(
                    cmd, cwd=self.targetpath, stderr=subprocess.STDOUT)
                print_status("\nResult: " + str(result))
            else:
                result = run_analyzer_quiet(cmd, self.targetpath)
            if result != 0:
                print("Error in creating primary proof obligations")
                if return_status:
                    return 1
                exit(1)
            pcfilename = (
                cfilename if cfilepath is None
                else os.path.join(cfilepath, cfilename))
            cfile = self.capp.get_file(pcfilename)
            cfile.reinitialize_tables()
            cfile.reload_ppos()
            cfile.reload_spos()
        except subprocess.CalledProcessError as args:
            if return_status:
                return 1
            print(args.output)
            print(args)
            exit(1)

        return 0

    def create_app_primary_proofobligations(
            self,
            po_cmd: str = "undefined-behavior-primary",
            processes: int = 1) -> None:
        """Call analyzer to create ppo's for all application files."""

        if processes > 1:

            def f(cfile: "CFile") -> None:
                cmd = self._create_file_primary_proofobligations_cmd_partial(
                    po_cmd=po_cmd)
                cmd.append(cfile.cfilename)
                if cfile.cfilepath is not None:
                    cmd.extend(["-cfilepath", cfile.cfilepath])
                self._execute_cmd(cmd)
                pcfilename = (
                    cfile.cfilename if cfile.cfilepath is None
                    else os.path.join(cfile.cfilepath, cfile.cfilename))
                cfile = self.capp.get_file(pcfilename)
                cfile.reinitialize_tables()
                cfile.reload_ppos()
                cfile.reload_spos()

            failed = self.capp.iter_files_parallel(f, processes)
            self._record_failures("creating primary proof obligations", failed)
        else:

            def f(cfile: "CFile") -> None:
                self.create_file_primary_proofobligations(
                    cfile.cfilename, cfile.cfilepath, po_cmd=po_cmd)

            self.capp.iter_files(f)

    def _generate_and_check_file_cmd_partial(
            self, cfilepath: Optional[str], domains: str, iteration: int) -> List[str]:
        cmd: List[str] = [
            self.canalyzer,
            "-summaries",
            self.chsummaries,
            "-command",
            "generate_and_check",
            "-domains",
            domains,
        ]
        if not (self.thirdpartysummaries is None):
            for s in self.thirdpartysummaries:
                cmd.extend(["-summaries", s])
        if not (self.contractpath is None):
            cmd.extend(["-contractpath", self.contractpath])
        cmd.extend(["-projectname", self.capp.projectname])
        cmd.extend(["-iteration", str(iteration)])
        if self.keep_system_includes:
            cmd.append("-keep_system_includes")
        cmd.extend(["-wordsize", str(self.wordsize)])
        if self.unreachability:
            cmd.append("-unreachability")
        if not self.strict_aliasing:
            cmd.append("-no-strict-aliasing")
        if self.verbose:
            cmd.append("-verbose")
        if self.disable_timing:
            cmd.append("-disable_timing")
        if self.collect_diagnostics:
            cmd.append("-diagnostics")
        cmd.append(self.targetpath)
        if cfilepath is not None:
            cmd.extend(["-cfilepath", cfilepath])
        cmd.append("-cfilename")
        return cmd

    def generate_and_check_file(
            self,
            cfilename: str,
            cfilepath: Optional[str],
            domains: str,
            iteration: int,
            return_status=False,
            chloglevel: str = "WARNING") -> int:
        """Generate invariants and check proof obligations for a single file.

        If return_status is False this method exits with 1 if the call to the
        ocaml analyzer fails. If return_status is True this method always returns
        the return status of the ocaml analyzer to the caller. The latter is
        typically used for the regression tests, such that subsequent tests will
        still be run.
"""

        try:
            cmd = self._generate_and_check_file_cmd_partial(cfilepath, domains, iteration)
            cmd.append(cfilename)
            cmd.extend(["-loglevel", chloglevel])
            chklogger.logger.info(
                "Calling AI to generate invariants: %s",
                " ".join(cmd))
            if self.verbose:
                result = subprocess.call(
                    cmd, cwd=self.targetpath, stderr=subprocess.STDOUT)
                print_status("\nResult: " + str(result))
            else:
                result = run_analyzer_quiet(cmd, self.targetpath)
                print_status("\nGenerate-and-check: result: " + str(result))
            if result != 0:
                if return_status:
                    return 1
                chklogger.logger.error(
                    "Error in generating invariants for %s", cfilename)
                exit(1)
        except subprocess.CalledProcessError as args:
            if return_status:
                return 1
            print(args.output)
            print(args)
            exit(1)

        return 0

    def generate_and_check_app(self, domains: str, iteration: int, processes: int = 1) -> None:
        """Generate invariants and check proof obligations for application."""

        if processes > 1:

            def f(cfile: "CFile") -> None:
                cmd = self._generate_and_check_file_cmd_partial(
                    cfile.cfilepath, domains, iteration)
                cmd.append(cfile.cfilename)
                self._execute_cmd(cmd)

            failed = self.capp.iter_files_parallel(f, processes)
            self._record_failures(
                "generate-and-check (round " + str(iteration) + ")", failed)
        else:

            def f(cfile: "CFile") -> None:
                self.generate_and_check_file(
                    cfile.cfilename, cfile.cfilepath, domains, iteration)

            self.capp.iter_files(f)
        self.capp.iter_files(self.reset_tables)


if __name__ == "__main__":

    pass
