# ------------------------------------------------------------------------------
# CodeHawk C Analyzer
# Author: Henny Sipma
# ------------------------------------------------------------------------------
# The MIT License (MIT)
#
# Copyright (c) 2023-2026  Aarno Labs, LLC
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
"""Implementation of commands for processing single files in the CLI.

The functions in this module support the commands available in the single-file
mode of the CodeHawk-C analyzer.

Naming conventions used in this module:

- pcfilename_c    full-path name of cfile analyzed
- cfilename       base name of cfile analyzed (without extension)
- cfilename_c     idem, with .c extension
- projectpath     full-path of directory in which cfilename_c resides
- targetpath      full-path of directory in which results are saved
- projectname     name under which results are saved

Unless specified otherwise the following defaults are used:

- targetpath : set equal to projectpath
- projectname: set to cfilename

The results are stored in the directory

  targetpath/projectname.cch

"""

import argparse
import json
import os
import shutil
import subprocess
import sys


from typing import (
    Any, Callable, cast, Dict, List, NoReturn, Optional, TYPE_CHECKING)

from chc.cmdline.AnalysisManager import AnalysisManager
from chc.cmdline.ParseManager import ParseManager
import chc.cmdline.jsonresultutil as JU

from chc.app.CApplication import CApplication
from chc.app.CPrettyPrinter import CPrettyPrinter

import chc.reporting.ProofObligations as RP

from chc.util.Config import Config
import chc.util.fileutil as UF
from chc.util.loggingutil import chklogger, LogLevel

if TYPE_CHECKING:
    from chc.invariants.CInvariantFact import CInvariantNRVFact
    from chc.app.CAttributes import CAttributes
    from chc.app.CInstr import CCallInstr
    from chc.app.CTyp import (
        CTypComp, CTypFloat, CTypFun, CTypInt, CTypPtr)
    from chc.proof.CFunctionPO import CFunctionPO


def print_error(m: str) -> None:
    sys.stderr.write(("*" * 80) + "\n")
    sys.stderr.write(m + "\n")
    sys.stderr.write(("*" * 80) + "\n")


def set_logging(
        level: str,
        path: str,
        logfilename: Optional[str],
        msg: str = "",
        mode: str = "a") -> None:

    if level in LogLevel.all() or logfilename is not None:
        if logfilename is not None:
            logfilename = os.path.join(path, logfilename)

        chklogger.set_chkc_logger(
            msg, level=level, logfilename=logfilename, mode=mode)


def cfile_parse_file(args: argparse.Namespace) -> NoReturn:
    """Parses a single file and saves the results in the .cch directory.

    This command runs the `cc` preprocessor on the single c-file presented and
    then calls the ocaml C analyzer to parse (using the goblint cil parser)
    the resulting .i file into ocaml data structures. These data structures
    are saved in the <projectname>.cch/a directory. The original c-file and
    the preprocessed i-file are saved in the <projectname>.cch/s directory.

    Note: When run on a MacOSX platform, the CIL parser may not be able to
    handle the syntax of the MacOS standard header files, if these are included
    in the c-file.
    """

    # arguments
    pcfilename: str = os.path.abspath(args.filename)
    opttgtpath: Optional[str] = args.tgtpath
    keep_system_includes: bool = args.keep_system_includes
    loglevel: str = args.loglevel
    logfilename: Optional[str] = args.logfilename
    logfilemode: str = args.logfilemode
    preprocessed_path: str = args.preprocessed_path
    tgtplatform: Optional[str] = args.tgtplatform
    optcontractpath: Optional[str] = args.contractpath

    try:
        UF.check_parser()
    except UF.CHError as e:
        print(str(e.wrap()))
        exit(1)

    if not os.path.isfile(os.path.abspath(pcfilename)):
        print_error("C source code file " + pcfilename + " not found")
        exit(1)

    if not pcfilename.endswith(".c"):
        print_error("C source code file should have extension .c")
        exit(1)

    projectpath = os.path.dirname(pcfilename)
    targetpath = projectpath if opttgtpath is None else opttgtpath
    cfilename_c = os.path.basename(pcfilename)
    cfilename = cfilename_c[:-2]
    projectname = cfilename

    if not os.path.isdir(targetpath):
        print_error("Target directory: " + targetpath + " does not exist")
        exit(1)

    set_logging(
        loglevel,
        targetpath,
        logfilename=logfilename,
        mode=logfilemode,
        msg="c-file parse invoked")

    chklogger.logger.info("Target path: %s", targetpath)

    # directory with companion specification files (default: cch_contracts
    # in the directory of the c file)
    if optcontractpath is not None:
        contractpath = os.path.abspath(optcontractpath)
    else:
        contractpath = os.path.join(projectpath, "cch_contracts")

    parsemanager = ParseManager(
        projectpath,
        projectname,
        targetpath,
        keep_system_includes=keep_system_includes,
        preprocessed_path=preprocessed_path,
        tgtplatform=tgtplatform,
        contractpath=contractpath)
    parsemanager.remove_semantics()
    parsemanager.initialize_paths()

    try:
        cfilename_i = parsemanager.preprocess_file_with_cc(cfilename_c)
        result = parsemanager.parse_ifile(cfilename_i)
        if result != 0:
            print("*" * 80)
            print("Error in parsing " + cfilename_c)
            if Config().platform == "macOS":
                print("  (Problem may be related to standard header files on macOS)")
            print("*" * 80)
            exit(1)
    except OSError as e:
        print_error("Error when parsing file: " + str(e))
        exit(1)

    parsemanager.save_semantics()

    chklogger.logger.info("cfile parse completed")

    exit(0)


def cfile_scan_op(args: argparse.Namespace) -> NoReturn:

    # arguments
    xcfilename: str = args.filename
    jsonoutput: bool = args.json
    outputfilename: Optional[str] = args.output
    loglevel: str = args.loglevel
    logfilename: Optional[str] = args.logfilename
    logfilemode: str = args.logfilemode

    projectpath = os.path.dirname(os.path.abspath(xcfilename))
    targetpath = projectpath
    targetpath = os.path.abspath(targetpath)
    cfilename_ext = os.path.basename(xcfilename)
    cfilename = cfilename_ext[:-2]
    projectname = cfilename

    set_logging(
        loglevel,
        targetpath,
        logfilename=logfilename,
        mode=logfilemode,
        msg="Command cfile scan-output-parameters invoked")

    chklogger.logger.info(
        "Project path: %s; target path: %s", projectpath, targetpath)

    parsearchive = UF.get_parse_archive(targetpath, projectname)

    if not os.path.isfile(parsearchive):
        print_error("Please run parser first on c file")
        exit(1)

    if os.path.isfile(parsearchive):
        os.chdir(targetpath)
        tarname = os.path.basename(parsearchive)
        cmd = ["tar", "xfz", os.path.basename(tarname)]
        result = subprocess.call(cmd, cwd=targetpath, stderr=subprocess.STDOUT)
        if result != 0:
            print_error("Error in extracting " + tarname)
            exit(1)

    def has_const_attribute(attrs: "CAttributes") -> bool:
        for attr in attrs.attributes:
            if "const" in attr.name:
                return True
        return False

    contractpath = os.path.join(targetpath, "chc_contracts")

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath, singlefile=True)

    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    ptrcandidates: List[Dict[str, Any]] = []
    opcandidates: List[Dict[str, Any]] = []

    for cfun in cfile.gfunctions.values():
        if cfun.varinfo.vname == "main":
            continue
        pp = CPrettyPrinter()
        fndecl = pp.function_declaration_str(cfun.varinfo).strip()
        cfuntyp = cfun.varinfo.vtype
        if not cfuntyp.is_function:
            continue
        cfuntyp = cast("CTypFun", cfuntyp)
        cfunargs = cfuntyp.funargs
        if cfunargs is None:
            continue
        cfunarguments = cfunargs.arguments
        if not any(cfunarg.typ.is_pointer for cfunarg in cfunarguments):
            continue
        candidate: Dict[str, Any] = {}
        candidate["name"] = cfun.vname
        candidate["signature"] = fndecl
        ptrargs = candidate["ptrargs"] = []
        for (index, cfunarg) in enumerate(cfunarguments):
            argtyp = cfunarg.typ.expand()
            if argtyp.is_pointer:
                disqualifiers: List[str] = []
                argtgttyp = cast("CTypPtr", argtyp).pointedto_type.expand()
                ptrarg: Dict[str, Any] = {}
                ptrarg["index"] = index
                ptrarg["name"] = cfunarg.name
                ptrarg["target-type"] = str(argtgttyp)
                if argtgttyp.attributes.length > 0:
                    ptrarg["attributes"] = (
                        [str(attr) for attr in argtgttyp.attributes.attributes])
                    if has_const_attribute(argtgttyp.attributes):
                        disqualifiers.append("const")
                if argtgttyp.is_int:
                    ptrarg["kind"] = ["int", cast("CTypInt", argtgttyp).ikind]
                    if "ichar" in ptrarg["kind"]:
                        disqualifiers.append("ichar")
                    elif "iuchar" in ptrarg["kind"]:
                        disqualifiers.append("iuchar")
                elif argtgttyp.is_float:
                    ptrarg["kind"] = ["float", cast("CTypFloat", argtgttyp).fkind]
                elif argtgttyp.is_void:
                    ptrarg["kind"] = ["void"]
                    disqualifiers.append("void")
                elif argtgttyp.is_pointer:
                    ptrarg["kind"] = ["pointer"]
                    disqualifiers.append("pointer")
                elif argtgttyp.is_struct:
                    ptrarg["kind"] = ["struct", cast("CTypComp", argtgttyp).name]
                elif argtgttyp.is_union:
                    ptrarg["kind"] = ["union", cast("CTypComp", argtgttyp).name]
                    disqualifiers.append("union")
                else:
                    ptrarg["kind"] = ["other"]
                if len(disqualifiers) > 0:
                    ptrarg["disqualifiers"] = disqualifiers
                else:
                    opcandidate: Dict[str, Any] = {}
                    opcandidate["function"] = cfun.varinfo.vname
                    opcandidate["arg-index"] = index
                    opcandidate["arg-name"] = cfunarg.name
                    opcandidate["arg-target-type"] = str(argtgttyp)
                    opcandidates.append(opcandidate)
                ptrargs.append(ptrarg)
        ptrcandidates.append(candidate)

    results: Dict[str, Any] = {}
    results["function-count"] = len(cfile.gfunctions.keys())
    results["ptr-candidates"] = ptrcandidates
    results["op-candidates"] = opcandidates

    if jsonoutput:
        jsonresult = JU.cfile_output_parameters_to_json_result(cfilename, results)
        jsonok = JU.jsonok("scan_output_parameters", jsonresult.content)
        if outputfilename is not None:
            with open(outputfilename, "w") as fp:
                json.dump(jsonok, fp, indent=2)
        else:
            resultstring = json.dumps(jsonok, indent=2)
            print(resultstring)

    exit(0)


def cfile_mk_headerfile(args: argparse.Namespace) -> NoReturn:
    """Produces a .c file with prototype definitions of functions and global variables.

    This command uses the results of the parse command to create a .c file
    that contains prototypes of all function definitions and the definitions
    of all global variables.
    """

    # arguments
    xcfilename: str = args.filename
    opttgtpath: Optional[str] = args.tgtpath
    loglevel: str = args.loglevel
    logfilename: Optional[str] = args.logfilename
    logfilemode: str = args.logfilemode
    xoutput: Optional[str] = args.output

    projectpath = os.path.dirname(os.path.abspath(xcfilename))
    targetpath = projectpath if opttgtpath is None else opttgtpath
    targetpath = os.path.abspath(targetpath)
    cfilename_ext = os.path.basename(xcfilename)
    cfilename = cfilename_ext[:-2]
    projectname = cfilename

    set_logging(
        loglevel,
        targetpath,
        logfilename=logfilename,
        mode=logfilemode,
        msg="Command cfile mk-headerfile was invoked")

    chklogger.logger.info(
        "Project path: %s; target path: %s", projectpath, targetpath)

    parsearchive = UF.get_parse_archive(targetpath, projectname)

    if not os.path.isfile(parsearchive):
        print_error("Please run parser first on c file")
        exit(1)

    if os.path.isfile(parsearchive):
        chklogger.logger.info("Directory is changed to %s", targetpath)
        os.chdir(targetpath)
        tarname = os.path.basename(parsearchive)
        cmd = ["tar", "xfz", os.path.basename(tarname)]
        chklogger.logger.info("Semantics is extracted from %s", tarname)
        result = subprocess.call(cmd, cwd=targetpath, stderr=subprocess.STDOUT)
        if result != 0:
            print_error("Error in extracting " + tarname)
            exit(1)
        chklogger.logger.info(
            "Semantics was successfully extracted from %s", tarname)

    contractpath = os.path.join(targetpath, "chc_contracts")

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath, singlefile=True)

    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    fheader = cfile.header_declarations()

    if xoutput is not None:
        outputfilename = xoutput + ".c"
        with open(outputfilename, "w") as fp:
            fp.write(fheader)
        print("Header data written to " + outputfilename)

    else:
        print(fheader)

    exit(0)


def cfile_cil_source(args: argparse.Namespace) -> NoReturn:
    """Outputs a textual representation of the CIL AST. """

    # arguments
    xcfilename: str = args.filename
    opttgtpath: Optional[str] = args.tgtpath
    loglevel: str = args.loglevel
    logfilename: Optional[str] = args.logfilename
    logfilemode: str = args.logfilemode
    xoutput: Optional[str] = args.output

    projectpath = os.path.dirname(os.path.abspath(xcfilename))
    targetpath = projectpath if opttgtpath is None else opttgtpath
    targetpath = os.path.abspath(targetpath)
    cfilename_ext = os.path.basename(xcfilename)
    cfilename = cfilename_ext[:-2]
    projectname = cfilename

    set_logging(
        loglevel,
        targetpath,
        logfilename=logfilename,
        mode=logfilemode,
        msg="Command cfile mk-headerfile was invoked")

    chklogger.logger.info(
        "Project path: %s; target path: %s", projectpath, targetpath)

    parsearchive = UF.get_parse_archive(targetpath, projectname)

    if not os.path.isfile(parsearchive):
        print_error("Please run parser first on c file")
        exit(1)

    if os.path.isfile(parsearchive):
        chklogger.logger.info("Directory is changed to %s", targetpath)
        os.chdir(targetpath)
        tarname = os.path.basename(parsearchive)
        cmd = ["tar", "xfz", os.path.basename(tarname)]
        chklogger.logger.info("Semantics is extracted from %s", tarname)
        result = subprocess.call(cmd, cwd=targetpath, stderr=subprocess.STDOUT)
        if result != 0:
            print_error("Error in extracting " + tarname)
            exit(1)
        chklogger.logger.info(
            "Semantics was successfully extracted from %s", tarname)

    contractpath = os.path.join(targetpath, "chc_contracts")

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath, singlefile=True)

    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    fcilsource = cfile.cil_source()

    if xoutput is not None:
        outputfilename = xoutput + ".cil.c"
        with open(outputfilename, "w") as fp:
            fp.write(fcilsource)
        print("Cil source code written to " + outputfilename)

    else:
        print(fcilsource)

    exit(0)


def cfile_analyze_file(args: argparse.Namespace) -> NoReturn:
    """Analyzes a single c-file and saves the results in the .cch directory.

    This command runs the ocaml C analyzer to

    1. generate proof obligations for the declarations and functions represented
       by the data structures saved by the parse command,
    2. generate invariants for these functions (targeted for the proof obligations),
    3. attempts to discharge the generated proof obligations with the generated
       invariants
    4. generates supporting proof obligations for proof obligations that were
       discharged against an api assumption (on the python side)
    5. repeats steps 2-4 until convergence (or some preset maximum is reached)

    All results are saved in the <projectname>.cch/a/ directory

    """

    # arguments
    xcfilename: str = args.filename
    opttgtpath: Optional[str] = args.tgtpath
    wordsize: Optional[int] = args.wordsize
    keep_system_includes: bool = args.keep_system_includes
    analysis: str = args.analysis
    verbose: bool = args.verbose
    analysisdomains: str = args.analysis_domains
    collectdiagnostics: bool = args.collect_diagnostics
    strict_aliasing: bool = not args.no_strict_aliasing
    loglevel: str = args.loglevel
    logfilename: Optional[str] = args.logfilename
    logfilemode: str = args.logfilemode

    projectpath = os.path.dirname(os.path.abspath(xcfilename))
    targetpath = projectpath if opttgtpath is None else opttgtpath
    targetpath = os.path.abspath(targetpath)
    cfilename_ext = os.path.basename(xcfilename)
    cfilename = cfilename_ext[:-2]
    projectname = cfilename

    po_cmd = analysis + "-primary"

    set_logging(
        loglevel,
        targetpath,
        logfilename=logfilename,
        mode=logfilemode,
        msg="Command cfile analyze was invoked")

    chklogger.logger.info(
        "Project path: %s; target path: %s", projectpath, targetpath)

    parsearchive = UF.get_parse_archive(targetpath, projectname)

    if not os.path.isfile(parsearchive):
        print_error("Please run parser first on c file")
        exit(1)

    cchpath = UF.get_cchpath(targetpath, projectname)

    if os.path.isdir(cchpath):
        chklogger.logger.info("Old analysis results: %s are removed", cchpath)
        shutil.rmtree(cchpath)

    if os.path.isfile(parsearchive):
        chklogger.logger.info("Directory is changed to %s", targetpath)
        os.chdir(targetpath)
        tarname = os.path.basename(parsearchive)
        cmd = ["tar", "xfz", os.path.basename(tarname)]
        chklogger.logger.info("Semantics is extracted from %s", tarname)
        result = subprocess.call(cmd, cwd=targetpath, stderr=subprocess.STDOUT)
        if result != 0:
            print_error("Error in extracting " + tarname)
            exit(1)
        chklogger.logger.info(
            "Semantics was successfully extracted from %s", tarname)

    contractpath = os.path.join(targetpath, "chc_contracts")

    capp = CApplication(
        projectpath,
        projectname,
        targetpath,
        contractpath,
        singlefile=True,
        keep_system_includes=keep_system_includes)

    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    try:
        am = AnalysisManager(
            capp,
            verbose=verbose,
            collectdiagnostics=collectdiagnostics,
            strict_aliasing=strict_aliasing,
            wordsize=wordsize,
            keep_system_includes=keep_system_includes)
    except UF.CHCError as e:
        print(str(e.wrap()))
        exit(1)

    am.create_file_primary_proofobligations(cfilename, po_cmd=po_cmd)
    am.reset_tables(cfile)
    capp.collect_post_assumes()

    am.generate_and_check_file(cfilename, None, analysisdomains, 0)
    am.reset_tables(cfile)
    capp.collect_post_assumes()

    for k in range(5):
        capp.update_spos()
        am.generate_and_check_file(cfilename, None, analysisdomains, k + 1)
        am.reset_tables(cfile)

    chklogger.logger.info("cfile analyze completed")

    exit(0)


def cfile_report_file(args: argparse.Namespace) -> NoReturn:
    """Reports the analysis results for a single file.

    This command loads the analysis results saved by the analysis command and
    prints the result statistics (in terms of proof obligations discharged),
    and optionally prints the indivual proof obligations embedded in the
    original source code (if available from the <projectname>.cch/s/ directory).

    """

    # arguments
    xcfilename: str = args.filename
    opttgtpath: Optional[str] = args.tgtpath
    canalysis: str = args.analysis
    cshowcode: bool = args.showcode
    cshowinvariants: bool = args.showinvariants
    cfunctions: Optional[List[str]] = args.functions
    copen: bool = args.open
    analysislevel: str = args.analysis_level
    showextcallers: bool = args.ext_callers
    closedprogram: bool = args.closed_program
    entrypoints: List[str] = args.entry_points or ["main"]
    showconsolidated: bool = args.consolidated
    jsonoutput: bool = args.json
    outputfile: Optional[str] = args.output
    loglevel: str = args.loglevel
    logfilename: Optional[str] = args.logfilename
    logfilemode: str = args.logfilemode

    projectpath = os.path.dirname(os.path.abspath(xcfilename))
    targetpath = projectpath if opttgtpath is None else opttgtpath
    targetpath = os.path.abspath(targetpath)
    cfilename_c = os.path.basename(xcfilename)
    cfilename = cfilename_c[:-2]
    projectname = cfilename

    set_logging(
        loglevel,
        targetpath,
        logfilename=logfilename,
        mode=logfilemode,
        msg="Command cfile report was invoked")

    cchpath = UF.get_cchpath(targetpath, projectname)
    contractpath = os.path.join(targetpath, "chc_contracts")

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath, singlefile=True)
    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    if jsonoutput:
        jsonresult = JU.file_proofobligations_to_json_result(cfile)
        if jsonresult.is_ok:
            jsonokresult = JU.jsonok("fileproofobligations", jsonresult.content)
            if outputfile:
                with open(outputfile + ".json", "w") as fp:
                    json.dump(jsonokresult, fp, indent=2)
            else:
                print(json.dumps(jsonokresult, indent=2))
        exit(0)

    def pofilter(po: "CFunctionPO") -> bool:
        if not po.in_analysis_level(analysislevel):
            return False
        if copen:
            return not po.is_closed
        else:
            return True

    if cfunctions is None:
        if cshowcode:
            print(RP.file_code_tostring(
                cfile, pofilter=pofilter, showinvs=cshowinvariants))

        print(RP.file_proofobligation_stats_tostring(
            cfile, level=analysislevel, showextcallers=showextcallers,
            closedprogram=closedprogram, entrypoints=entrypoints,
            showconsolidated=showconsolidated))

        def callsite_str(instr: "CCallInstr") -> str:
            return (
                instr.parent.cfile.name + ".c:"
                + instr.parent.cfun.name + ":"
                + str(instr.location.line)
            )

        if canalysis == "outputparameters":
            for cfun in cfile.functions.values():
                print("\nFunction: " + cfun.name)
                print(str(cfun.analysis_digests))

        exit(0)

    for fnname in cfunctions:
        if cfile.has_function_by_name(fnname):
            cfun = cfile.get_function_by_name(fnname)
            print(RP.function_code_tostring(cfun, pofilter=pofilter))

    print(RP.file_proofobligation_stats_tostring(
        cfile, level=analysislevel, showextcallers=showextcallers,
        closedprogram=closedprogram, entrypoints=entrypoints,
        showconsolidated=showconsolidated))
    exit(0)


def cfile_run_file(args: argparse.Namespace) -> NoReturn:
    """Parses, analyzes, and outputs a report for a single file."""

    # arguments
    pcfilename: str = os.path.abspath(args.filename)
    opttgtpath: Optional[str] = args.tgtpath
    keep_system_includes: bool = args.keep_system_includes
    analysis: str = args.analysis
    analysisdomains: str = args.analysis_domains
    collectdiagnostics: bool = args.collect_diagnostics
    strict_aliasing: bool = not args.no_strict_aliasing
    tgtplatform: Optional[str] = args.tgtplatform
    cshowcode: bool = args.showcode
    copen: bool = args.open
    cshowinvariants: bool = args.showinvariants
    jsonoutput: bool = args.json
    outputfile: Optional[str] = args.output
    verbose: bool = args.verbose
    loglevel: str = args.loglevel
    logfilename: Optional[str] = args.logfilename
    logfilemode: str = args.logfilemode

    try:
        UF.check_parser()
    except UF.CHError as e:
        print(str(e.wrap()))
        exit(1)

    if not os.path.isfile(os.path.abspath(pcfilename)):
        print_error("C source code file " + pcfilename + " not found")
        exit(1)

    if not pcfilename.endswith(".c"):
        print_error("C source code file should have extension .c")
        exit(1)

    projectpath = os.path.dirname(os.path.abspath(pcfilename))
    targetpath = projectpath if opttgtpath is None else opttgtpath
    targetpath = os.path.abspath(targetpath)
    cfilename_c = os.path.basename(pcfilename)
    cfilename = cfilename_c[:-2]
    projectname = cfilename

    po_cmd = analysis + "-primary"

    if not os.path.isdir(targetpath):
        print_error("Target directory: " + targetpath + " does not exist")
        exit(1)

    set_logging(
        loglevel,
        targetpath,
        logfilename=logfilename,
        mode=logfilemode,
        msg="Command cfile run was invoked")

    chklogger.logger.info("Target path: %s", targetpath)

    # companion specification files from cch_contracts in the directory of
    # the c file (as in c-file parse)
    parsemanager = ParseManager(
        projectpath,
        projectname,
        targetpath,
        keep_system_includes=keep_system_includes,
        tgtplatform=tgtplatform,
        contractpath=os.path.join(projectpath, "cch_contracts"))
    parsemanager.remove_semantics()
    parsemanager.initialize_paths()

    try:
        cfilename_i = parsemanager.preprocess_file_with_cc(cfilename_c)
        result = parsemanager.parse_ifile(cfilename_i)
        if result != 0:
            print("*" * 80)
            print("Error in parsing " + cfilename_c)
            if Config().platform == "macOS":
                print("  (Problem may be related to standard header files on macOS)")
            print("*" * 80)
            exit(1)
    except OSError as e:
        print_error("Error when parsing file: " + str(e))
        exit(1)

    parsemanager.save_semantics()

    chklogger.logger.info("cfile parse completed")

    parsearchive = UF.get_parse_archive(targetpath, projectname)

    if not os.path.isfile(parsearchive):
        print_error("Please run parser first on c file")
        exit(1)

    cchpath = UF.get_cchpath(targetpath, projectname)

    if os.path.isdir(cchpath):
        chklogger.logger.info("Old analysis results: %s are removed", cchpath)
        shutil.rmtree(cchpath)

    if os.path.isfile(parsearchive):
        chklogger.logger.info("Directory is changed to %s", targetpath)
        os.chdir(targetpath)
        tarname = os.path.basename(parsearchive)
        cmd = ["tar", "xfz", os.path.basename(tarname)]
        chklogger.logger.info("Semantics is extracted from %s", tarname)
        result = subprocess.call(cmd, cwd=targetpath, stderr=subprocess.STDOUT)
        if result != 0:
            print_error("Error in extracting " + tarname)
            exit(1)
        chklogger.logger.info(
            "Semantics was successfully extracted from %s", tarname)

    contractpath = os.path.join(targetpath, "chc_contracts")

    capp = CApplication(
        projectpath,
        projectname,
        targetpath,
        contractpath,
        singlefile=True,
        keep_system_includes=keep_system_includes)

    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    am = AnalysisManager(
        capp,
        verbose=verbose,
        collectdiagnostics=collectdiagnostics,
        strict_aliasing=strict_aliasing,
        keep_system_includes=keep_system_includes)

    am.create_file_primary_proofobligations(cfilename, po_cmd=po_cmd)
    am.reset_tables(cfile)
    capp.collect_post_assumes()

    am.generate_and_check_file(cfilename, None, analysisdomains, 0)
    am.reset_tables(cfile)
    capp.collect_post_assumes()

    for k in range(5):
        capp.update_spos()
        am.generate_and_check_file(cfilename, None, analysisdomains, k + 1)
        am.reset_tables(cfile)

    chklogger.logger.info("cfile analyze completed")

    capp = CApplication(
        projectpath,
        projectname,
        targetpath,
        contractpath,
        singlefile=True,
        keep_system_includes=keep_system_includes)
    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    if jsonoutput:
        jsonresult = JU.file_proofobligations_to_json_result(cfile)
        if jsonresult.is_ok:
            jsonokresult = JU.jsonok("fileproofobligations", jsonresult.content)
            if outputfile:
                with open(outputfile + ".json", "w") as fp:
                    json.dump(jsonokresult, fp, indent=2)
            else:
                print(json.dumps(jsonokresult, indent=2))
        exit(0)

    def pofilter(po: "CFunctionPO") -> bool:
        if copen:
            return (po.is_finding or (not po.is_closed))
        else:
            return True

    if cshowcode:
        print(RP.file_code_tostring(
            cfile, pofilter=pofilter, showinvs=cshowinvariants))

    print(RP.file_proofobligation_stats_tostring(cfile))

    if analysis == "outputparameters":
        for cfun in cfile.functions.values():
            print("\nFunction: " + cfun.name)
            print(str(cfun.analysis_digests))

    exit(0)


def cfile_investigate_file(args: argparse.Namespace) -> NoReturn:
    """Shows a list of open, delegated, and violated proof obligations.

    The proof obligations are presented grouped by proof obliigation type and
    function. The proof obligation types can be optionally restricted by listing
    the proof obliigations of interest (e.g., not-null) explicitly.
    """

    # arguments
    xcfilename: str = args.filename
    opttgtpath: Optional[str] = args.tgtpath
    predicates: Optional[List[str]] = args.predicates
    referrals: bool = args.referrals
    loglevel: str = args.loglevel
    logfilename: Optional[str] = args.logfilename
    logfilemode: str = args.logfilemode

    projectpath = os.path.dirname(os.path.abspath(xcfilename))
    targetpath = projectpath if opttgtpath is None else opttgtpath
    targetpath = os.path.abspath(targetpath)
    cfilename_c = os.path.basename(xcfilename)
    cfilename = cfilename_c[:-2]
    projectname = cfilename

    set_logging(
        loglevel,
        targetpath,
        logfilename=logfilename,
        mode=logfilemode,
        msg="Command cfile report was invoked")

    cchpath = UF.get_cchpath(targetpath, projectname)
    contractpath = os.path.join(targetpath, "chc_contracts")

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath, singlefile=True)
    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    def pofilter(po: "CFunctionPO") -> bool:
        if predicates is not None:
            return po.predicate_name in predicates
        else:
            return True

    openppos = cfile.get_open_ppos()
    violations = cfile.get_ppos_violated()
    delegated = cfile.get_ppos_delegated()

    # TODO: add spos

    lines: List[str] = []

    def header(s: str) -> str:
        return (s + ":\n" + ("=" * 80))

    if len(openppos) > 0:
        lines.append(header("Open primary proof obligations"))
        lines.append(RP.tag_file_function_pos_tostring(openppos, pofilter=pofilter))

    if len(violations) > 0:
        lines.append(header("Primary proof obligations violated"))
        lines.append(RP.tag_file_function_pos_tostring(
            violations, pofilter=pofilter))

    if len(delegated) > 0:
        lines.append(header("Primary proof obligations delegated"))
        lines.append(RP.tag_file_function_pos_tostring(delegated, pofilter=pofilter))

    if referrals:

        # TODO: associate with proof obligation

        lines.append(header("Referrals"))
        result: List["CFunctionPO"] = []
        for ppo in openppos:
            if ppo.has_referral_diagnostic():
                result.append(ppo)

        for ppo in result:
            referral = ppo.get_referral_diagnostics()
            for k in referral:
                lines.append(f"  {k}: {referral[k]}")

    print("\n".join(lines))

    exit(0)


def cfile_query_invariants(args: argparse.Namespace) -> NoReturn:

    # arguments
    xcfilename: str = args.filename
    opttgtpath: Optional[str] = args.tgtpath
    xfunction: str = args.function
    xline: int = args.line

    projectpath = os.path.dirname(os.path.abspath(xcfilename))
    targetpath = projectpath if opttgtpath is None else opttgtpath
    targetpath = os.path.abspath(targetpath)
    cfilename_c = os.path.basename(xcfilename)
    cfilename = cfilename_c[:-2]
    projectname = cfilename

    cchpath = UF.get_cchpath(targetpath, projectname)
    contractpath = os.path.join(targetpath, "chc_contracts")

    if not UF.check_analysis_results_files(targetpath, projectname, None, cfilename):
        print_error("No analysis results found for " + cfilename
                    + ". Please run analyzer first.")
        exit(1)

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath, singlefile=True)
    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    if not cfile.has_function_by_name(xfunction):
        print_error("No function found with name " + xfunction)
        exit(1)

    cfun = cfile.get_function_by_name(xfunction)
    ppos = cfun.get_ppos()
    contexts = {ppo.context for ppo in ppos if ppo.line == xline}

    print("Invariants for function " + xfunction + ", line " + str(xline))
    if len(contexts) == 0:
        print("\nNo ast positions found with invariants on line " + str(xline) + ".")
        exit(0)

    for ctxt in contexts:
        print("\nAST position: " + str(ctxt))
        print("-" * (len(str(ctxt)) + 14))
        invs = cfun.invarianttable.get_sorted_invariants(ctxt)
        nrvfacts: List[str] = []
        for inv in invs:
            if inv.is_nrv_fact:
                inv = cast("CInvariantNRVFact", inv)
                if not inv.variable.is_check_variable:
                    nrvfacts.append(str(inv))
        print("\n".join(nrvfacts))

    exit(0)


def cfile_testlibc_summary(args: argparse.Namespace) -> NoReturn:
    """Runs one of the programs in tests/libcsummaries

    A combination of a header file and a function name from that header may
    have a test program associated with it (see tests/testfiles.json).
    """

    # arguments
    cheader: str = args.header
    cfnname: str = args.function
    cshowcode: bool = args.showcode
    copen: bool = args.open
    loglevel: str = args.loglevel
    logfilename: Optional[str] = args.logfilename
    logfilemode: str = args.logfilemode

    try:
        (projectpath, cfilename_c) = UF.get_libc_summary_test(cheader, cfnname)
    except UF.CHCError as e:
        print(str(e.wrap()))
        exit(1)

    targetpath = projectpath
    cfilename = cfilename_c[:-2]
    projectname = cfilename

    if not os.path.isdir(targetpath):
        print_error(f"Target directory: {targetpath} does not exist")
        exit(1)

    set_logging(
        loglevel,
        targetpath,
        logfilename=logfilename,
        mode=logfilemode,
        msg="cfile test-libc-summary invoked")

    parsemanager = ParseManager(projectpath, projectname, targetpath)
    parsemanager.remove_semantics()
    parsemanager.initialize_paths()

    try:
        cfilename_i = parsemanager.preprocess_file_with_cc(cfilename_c)
        result = parsemanager.parse_ifile(cfilename_i)
        if result != 0:
            print("*" * 80)
            print("Error in parsing " + cfilename_c)
            if Config().platform == "macOS":
                print("  (Problem may be related to standard header files on macOS)")
            print("*" * 80)
            exit(1)
    except OSError as e:
        print_error("Error when parsing file: " + str(e))
        exit(1)

    chklogger.logger.info("cfile parse completed")

    cchpath = UF.get_cchpath(targetpath, projectname)

    contractpath = os.path.join(targetpath, "chc_contracts")

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath, singlefile=True)

    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    am = AnalysisManager(capp, verbose=False)

    am.create_file_primary_proofobligations(cfilename)
    am.reset_tables(cfile)
    capp.collect_post_assumes()

    am.generate_and_check_file(cfilename, None, "llrvisp", 0)
    am.reset_tables(cfile)
    capp.collect_post_assumes()

    for k in range(5):
        capp.update_spos()
        am.generate_and_check_file(cfilename, None, "llrvisp", k + 1)
        am.reset_tables(cfile)

    chklogger.logger.info("cfile analyze completed")

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath, singlefile=True)
    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    def pofilter(po: "CFunctionPO") -> bool:
        if copen:
            return not po.is_closed
        else:
            return True

    if cshowcode:
        print(RP.file_code_tostring(cfile, pofilter=pofilter))

    print(RP.file_proofobligation_stats_tostring(cfile))

    # TODO: add investigation output

    exit(0)


def cfile_showglobals(args: argparse.Namespace) -> NoReturn:
    """Shows the global definitions and declarations in a c-file."""

    # arguments
    xcfilename: str = args.filename
    opttgtpath: Optional[str] = args.tgtpath

    projectpath = os.path.dirname(os.path.abspath(xcfilename))
    targetpath = projectpath if opttgtpath is None else opttgtpath
    cfilename_c = os.path.basename(xcfilename)
    cfilename = cfilename_c[:-2]
    projectname = cfilename

    cchpath = UF.get_cchpath(targetpath, projectname)
    contractpath = os.path.join(targetpath, "chc_contracts")

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath, singlefile=True)
    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    lines: List[str] = []

    def header(s: str) -> str:
        return ("\n" + ("-" * 80) + "\n" + s + "\n" + ("-" * 80))

    if len(cfile.gcomptagdefs) > 0:
        lines.append(header("Global struct definitions"))
        for gcdef in cfile.gcomptagdefs.values():
            lines.append(str(gcdef))
            lines.append(str(gcdef.compinfo))

    if len(cfile.gcomptagdecls) > 0:
        lines.append(header("Global struct declarations"))
        for gcdecl in cfile.gcomptagdecls.values():
            lines.append(str(gcdecl))

    if len(cfile.genumtagdefs) > 0:
        lines.append(header("Global enum definitions"))
        for gedef in cfile.genumtagdefs.values():
            lines.append(str(gedef))

    if len(cfile.genumtagdecls) > 0:
        lines.append(header("Global enum declarations"))
        for gedecl in cfile.genumtagdecls.values():
            lines.append(str(gedecl))

    if len(cfile.gvardefs) > 0:
        lines.append(header("Global variable definitions"))
        for gvdef in cfile.gvardefs.values():
            lines.append(str(gvdef))

    if len(cfile.gfunctions) > 0:
        lines.append(header("Function declarations"))
        for gfun in cfile.gfunctions.values():
            lines.append(str(gfun))

    if len(cfile.gtypes) > 0:
        lines.append(header("Global type declarations"))
        for gtype in cfile.gtypes.values():
            lines.append(str(gtype))

    print("\n".join(lines))
    exit(0)
