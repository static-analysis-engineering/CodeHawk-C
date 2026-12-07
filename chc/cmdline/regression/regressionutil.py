# ------------------------------------------------------------------------------
# CodeHawk C Analyzer
# Author: Henny Sipma
# ------------------------------------------------------------------------------
# The MIT License (MIT)
#
# Copyright (c) 2026  Aarno Labs, LLC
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
"""Command-line interface to run regression tests."""

import argparse
import json
import os
import subprocess
import shutil
import sys
import tempfile

from typing import Any, cast, Dict, List, NoReturn, TYPE_CHECKING

from chc.app.CApplication import CApplication
from chc.linker.CLinker import CLinker
from chc.cmdline.AnalysisManager import AnalysisManager
from chc.cmdline.ParseManager import ParseManager
from chc.proof.ConsolidatedStatus import ConsolidatedStatus
from chc.reporting.VerificationReport import (
    VerificationReport, findings_tostring)

import chc.util.fileutil as UF

if TYPE_CHECKING:
    from chc.app.CFile import CFile
    from chc.app.CFunction import CFunction
    from chc.proof.OutputParameterStatus import OutputParameterStatus
    from chc.proof.CPOPredicate import CPONoCapture


def print_error(m: str) -> None:
    sys.stderr.write(("*" * 80) + "\n")
    sys.stderr.write(m + "\n")
    sys.stderr.write(("*" * 80) + "\n")


def get_tests() -> List[Dict[str, Any]]:
    testsfile = UF.get_regression_tests_json_file()

    with open(testsfile, "r") as fp:
        return json.load(fp).get("tests", [])
    return []


def has_test(cfilename: str) -> bool:
    tests = get_tests()

    return any(test.get("filename", "?") == cfilename for test in tests)


def get_test(cfilename: str) -> Dict[str, Any]:
    for test in get_tests():
        if test.get("filename", "?") == cfilename:
            return test
    raise UF.CHError("No test found with name " + cfilename)


def regression_list(args: argparse.Namespace) -> NoReturn:

    testsfile = UF.get_regression_tests_json_file()

    with open(testsfile, "r") as fp:
        testlist = json.load(fp).get("tests", [])

    print("Regression tests listed:")
    for testrec in testlist:
        print(" - " + testrec.get("filename"))

    exit(0)


def run_regression_test_file(
        testspec: Dict[str, Any],
        loglevel="WARNING") -> str:

    try:
        UF.check_parser()
    except UF.CHError as e:
        print_error(str(e.wrap()))
        exit(1)

    if testspec.get("project", False):
        return run_regression_test_project(testspec, loglevel=loglevel)

    cfilename = testspec.get("filename", "?")

    def returnmsg(s: str) -> str:
        return cfilename.ljust(32) + "[" + s.ljust(50) + "]"

    pcfile_c = UF.get_regression_testfile_path(cfilename)
    projectpath = os.path.dirname(os.path.abspath(pcfile_c))
    targetpath = projectpath
    cfilename_c = os.path.basename(pcfile_c)
    cfilename = cfilename_c[:-2]
    projectname = cfilename

    # optional: "analysis": "outputparameters" (default: undefined-behavior)
    po_cmd = testspec.get("analysis", "undefined-behavior") + "-primary"
    analysisdomains = "llrvisp"

    parsemanager = ParseManager(
        projectpath,
        projectname,
        targetpath,
        tgtplatform=testspec.get("tgtplatform"),
        contractpath=os.path.join(projectpath, "cch_contracts"))
    parsemanager.remove_semantics()
    parsemanager.initialize_paths()

    try:
        cfilename_i = parsemanager.preprocess_file_with_cc(cfilename_c)
        result = parsemanager.parse_ifile(cfilename_i, chloglevel=loglevel)
        if result != 0:
            return returnmsg("Error in parsing")
    except OSError as e:
        return returnmsg("Failed: Error in parsing: " + str(e))

    parsemanager.save_semantics()
    parsearchive = UF.get_parse_archive(targetpath, projectname)

    if not os.path.isfile(parsearchive):
        print_error("Please run parser first on c file")
        exit(1)

    cchpath = UF.get_cchpath(targetpath, projectname)

    if os.path.isdir(cchpath):
        shutil.rmtree(cchpath)

    if os.path.isfile(parsearchive):
        os.chdir(targetpath)
        tarname = os.path.basename(parsearchive)
        cmd = ["tar", "xfz", os.path.basename(tarname)]
        result = subprocess.call(cmd, cwd=targetpath)
        if result != 0:
            return returnmsg("Failed: Error in extracting")

    contractpath = os.path.join(targetpath, "chc_contracts")

    capp = CApplication(
        projectpath,
        projectname,
        targetpath,
        contractpath,
        singlefile=True,
        keep_system_includes=True)

    capp.initialize_single_file(cfilename)
    cfile = capp.get_cfile()

    am = AnalysisManager(
        capp,
        verbose=False,
        collectdiagnostics=False,
        keep_system_includes=True)

    status = am.create_file_primary_proofobligations(
        cfilename, po_cmd=po_cmd, return_status=True, chloglevel=loglevel)
    if status != 0:
        return returnmsg("Failed in creating primary proof obligations")
    am.reset_tables(cfile)
    capp.collect_post_assumes()

    status = am.generate_and_check_file(
        cfilename,
        None,
        analysisdomains,
        0,
        return_status=True,
        chloglevel=loglevel)
    if status != 0:
        return returnmsg("Failed in generate-and-check (round 0)")
    am.reset_tables(cfile)
    capp.collect_post_assumes()

    for k in range(5):
        capp.update_spos()
        status = am.generate_and_check_file(
            cfilename, None, analysisdomains, k + 1, return_status=True)
        if status != 0:
            return returnmsg("Failed in generate-and-check (round "
                             + str(k + 1) + ")")
        am.reset_tables(cfile)

    return returnmsg(check_expectations(
        testspec, capp, list(cfile.get_functions()), cfilename))


def run_regression_test_project(
        testspec: Dict[str, Any],
        loglevel="WARNING") -> str:
    """Run a multi-file regression test: filename is a directory in the
    regression test directory that holds the source files listed in files
    (relative to that directory). The compile commands are created here (with
    absolute paths), so that no generated file is part of the test; the
    files are parsed, linked, and analyzed as a project, in the same rounds
    as c-project analyze."""

    projectname = testspec.get("filename", "?")

    def returnmsg(s: str) -> str:
        return projectname.ljust(32) + "[" + s.ljust(50) + "]"

    projectpath = os.path.join(UF.get_regression_test_path(), projectname)
    if not os.path.isdir(projectpath):
        return returnmsg("Failed: project directory not found")
    projectpath = os.path.abspath(projectpath)
    targetpath = projectpath
    contractpath = os.path.join(projectpath, "cch_contracts")

    compilecommands: List[Dict[str, Any]] = [
        {"directory": projectpath,
         "file": os.path.join(projectpath, f),
         "arguments": ["gcc", "-c", os.path.join(projectpath, f)]}
        for f in testspec.get("files", [])]
    if len(compilecommands) == 0:
        return returnmsg("Failed: no files listed")

    # optional: "analysis": "outputparameters" (default: undefined-behavior)
    po_cmd = testspec.get("analysis", "undefined-behavior") + "-primary"
    analysisdomains = "llrvisp"

    parsemanager = ParseManager(
        projectpath,
        projectname,
        targetpath,
        verbose=False,
        tgtplatform=testspec.get("tgtplatform"),
        contractpath=contractpath)
    parsemanager.remove_semantics()
    parsemanager.initialize_paths()
    # the parser saves the compile commands file with the results: write it
    # outside the test directory
    ccdir = tempfile.mkdtemp(prefix="chc-regression-")
    ccfile = os.path.join(ccdir, "compile_commands.json")
    try:
        with open(ccfile, "w") as fp:
            json.dump(compilecommands, fp, indent=2)
        if parsemanager.parse_with_ccommands(
                compilecommands, compilecommandsfile=ccfile) != 0:
            return returnmsg("Error in parsing")
    except (OSError, UF.CHCError) as e:
        return returnmsg("Failed: Error in parsing: " + str(e))
    finally:
        shutil.rmtree(ccdir, ignore_errors=True)
    parsemanager.save_semantics()

    try:
        UF.check_cch_semantics(projectpath, projectname, deletesemantics=True)
    except UF.CHError as e:
        return returnmsg("Failed: " + str(e))

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath,
        keep_system_includes=True)

    def save_xrefs(f: "CFile") -> None:
        capp.indexmanager.save_xrefs(
            capp.projectpath, projectname, f.cfilepath, f.cfilename, f.index)

    linker = CLinker(capp)
    linker.link_compinfos()
    linker.link_varinfos()
    capp.iter_files(save_xrefs)
    linker.save_global_compinfos()

    capp = CApplication(
        projectpath, projectname, targetpath, contractpath,
        keep_system_includes=True)
    am = AnalysisManager(
        capp,
        verbose=False,
        collectdiagnostics=False,
        keep_system_includes=True)

    try:
        am.create_app_primary_proofobligations(po_cmd=po_cmd, processes=1)
        capp.reinitialize_tables()
        capp.collect_post_assumes()
        am.generate_and_check_app(analysisdomains, 0, processes=1)
        capp.reinitialize_tables()
        capp.update_spos()
        for k in range(5):
            capp.update_spos()
            am.generate_and_check_app(analysisdomains, k + 1, processes=1)
            capp.reinitialize_tables()
    except UF.CHError as e:
        return returnmsg("Failed in analysis: " + str(e))

    fns: List["CFunction"] = [
        fn for cfile in capp.cfiles for fn in cfile.get_functions()]
    return returnmsg(check_expectations(testspec, capp, fns, projectname))


def check_expectations(
        testspec: Dict[str, Any],
        capp: CApplication,
        fns: List["CFunction"],
        cfilename: str) -> str:
    """Return the result message of checking the expected results of the
    test specification against the proof obligations of the functions
    (all functions of the file or of the project)."""

    statusresults: Dict[str, int] = {}

    for fn in fns:
        ppos = fn.get_ppos()
        for ppo in ppos:
            statusresults.setdefault(ppo.status, 0)
            statusresults[ppo.status] += 1

    expected = testspec.get("expected", {})
    for (s, c) in expected.items():
        if s in statusresults:
            if not statusresults[s] == expected[s]:
                resultmsg = (
                    "Failed: Expected " + s + ":" + str(c)
                    + ", but found " + s + ":" + str(statusresults[s]))
                break
        else:
            resultmsg = (
                "Failed: Expected " + s + ":" + str(c)
                + ", but found none for " + s)
            break

    else:
        resultmsg = "Passed " + ("." * 43)

    # optional (project tests): number of primary proof obligations per file
    # (file name relative to the project directory, without extension)
    expectedfileppos = testspec.get("expected-file-ppos", {})
    if resultmsg.startswith("Passed") and len(expectedfileppos) > 0:
        fileppos: Dict[str, int] = {}
        for fn in fns:
            fileppos.setdefault(fn.cfile.name, 0)
            fileppos[fn.cfile.name] += len(fn.get_ppos())
        for (f, c) in expectedfileppos.items():
            if fileppos.get(f, 0) != c:
                resultmsg = (
                    "Failed: Expected " + str(c) + " ppos in " + f
                    + ", but found " + str(fileppos.get(f, 0)))
                break

    # optional: number of primary proof obligations per predicate (all
    # functions), e.g., {"output_parameter-no-escape": 0}; a predicate with
    # expected count 0 must not occur
    expectedpreds = testspec.get("expected-predicates", {})
    if resultmsg.startswith("Passed") and len(expectedpreds) > 0:
        predcounts: Dict[str, int] = {}
        for fn in fns:
            for ppo in fn.get_ppos():
                predcounts.setdefault(ppo.predicate_name, 0)
                predcounts[ppo.predicate_name] += 1
        for (p, c) in expectedpreds.items():
            if predcounts.get(p, 0) != c:
                resultmsg = (
                    "Failed: Expected " + str(c) + " " + p
                    + ", but found " + str(predcounts.get(p, 0)))
                break

    # optional: api assumptions per function, as {"function": [predicates]}
    # (the printed form of the predicates, in any order); distinguishes a
    # proof obligation discharged against a declared precondition from one
    # delegated to the api (both have status safe)
    expectedapi = testspec.get("expected-api-assumptions", {})
    if resultmsg.startswith("Passed") and len(expectedapi) > 0:
        fnapis: Dict[str, List[str]] = {}
        for fn in fns:
            fnapis[fn.name] = sorted(
                str(a.predicate) for a in fn.api.api_assumptions.values())
        for (f, preds) in expectedapi.items():
            if fnapis.get(f) != sorted(preds):
                resultmsg = "Failed: api assumptions of " + f + " differ"
                print_error(
                    cfilename + ": api assumptions of " + f + ": expected "
                    + str(sorted(preds)) + ", but found "
                    + str(fnapis.get(f)))
                break

    # optional: status of individual primary proof obligations, as
    # {"function:predicate": status} (the printed form of the predicate;
    # status as reported, e.g., safe, open, violation); every primary proof
    # obligation of the function with that predicate must have that status
    expectedpostatus = testspec.get("expected-po-status", {})
    if resultmsg.startswith("Passed") and len(expectedpostatus) > 0:
        postatus: Dict[str, List[str]] = {}
        for fn in fns:
            for ppo in fn.get_ppos():
                key = fn.name + ":" + str(ppo.predicate)
                postatus.setdefault(key, []).append(ppo.status)
        for (k, st) in expectedpostatus.items():
            found = postatus.get(k, [])
            if len(found) == 0 or any(x != st for x in found):
                resultmsg = "Failed: status of " + k + " differs"
                print_error(
                    cfilename + ": status of " + k + ": expected " + st
                    + ", but found " + str(found))
                break

    # optional: status of supporting proof obligations, as
    # {"function:line:predicate-name": status} (e.g., the return-site
    # obligations of contract postconditions); every supporting proof
    # obligation with the key must have the status
    expectedspostatus = testspec.get("expected-spo-status", {})
    if resultmsg.startswith("Passed") and len(expectedspostatus) > 0:
        spostatus: Dict[str, List[str]] = {}
        for fn in fns:
            for spo in fn.get_spos():
                key = (
                    fn.name + ":" + str(spo.line) + ":" + spo.predicate_name)
                spostatus.setdefault(key, []).append(spo.status)
        for (k, st) in expectedspostatus.items():
            found = spostatus.get(k, [])
            if len(found) == 0 or any(x != st for x in found):
                resultmsg = "Failed: status of " + k + " differs"
                print_error(
                    cfilename + ": status of " + k + ": expected " + st
                    + ", but found " + str(found))
                break

    # optional (analysis outputparameters): status of the candidate output
    # parameters, as {"function:parameter": status}, with status one of
    # unknown, viable, rejected, written, unaltered
    expectedops = testspec.get("expected-outputparameters", {})
    if resultmsg.startswith("Passed") and len(expectedops) > 0:
        def opstatus(s: "OutputParameterStatus") -> str:
            if s.is_rejected:
                return "rejected"
            if s.is_written:
                return "written"
            if s.is_unaltered:
                return "unaltered"
            if s.is_viable:
                return "viable"
            return "unknown"

        opresults: Dict[str, str] = {}
        for fn in fns:
            for op in fn.analysis_digests.outputparameters():
                key = fn.name + ":" + op.parameter.vname
                opresults[key] = opstatus(op.status)
        for (k, s) in expectedops.items():
            if opresults.get(k) != s:
                resultmsg = (
                    "Failed: Expected output parameter " + k + ": " + s
                    + ", but found " + str(opresults.get(k, "none")))
                break

    # optional: status counts of the supporting proof obligations (e.g.,
    # return-site proof obligations that check contract postconditions)
    expectedspo = testspec.get("expected-spo", {})
    if resultmsg.startswith("Passed") and len(expectedspo) > 0:
        spostatus2: Dict[str, int] = {}
        for fn in fns:
            for spo in fn.get_spos():
                spostatus2.setdefault(spo.status, 0)
                spostatus2[spo.status] += 1
        for (s, c) in expectedspo.items():
            if spostatus2.get(s, 0) != c:
                resultmsg = (
                    "Failed: Expected spo " + s + ":" + str(c)
                    + ", but found " + s + ":" + str(spostatus2.get(s, 0)))
                break

    # optional (analyzer issue #79): the no-capture proof obligations per
    # function, as {"function": ["kind:status", ...]} in any order, with kind
    # the sink kind (st, ret, arg, cv, ao, asm, sr) and a prefix "P:" for a
    # primary proof obligation (declared captures of an exported function);
    # every function with no-capture proof obligations must be listed
    expectednocap = testspec.get("expected-no-capture")
    if resultmsg.startswith("Passed") and expectednocap is not None:
        nocap: Dict[str, List[str]] = {}
        nocaplines: Dict[str, List[str]] = {}
        for fn in fns:
            for (prefix, pos) in (("P:", fn.get_ppos()), ("", fn.get_spos())):
                for po in pos:
                    if po.predicate_name != "no-capture":
                        continue
                    kind = cast("CPONoCapture", po.predicate).sink_kind
                    entry = prefix + kind + ":" + po.status
                    nocap.setdefault(fn.name, []).append(entry)
                    nocaplines.setdefault(fn.name, []).append(
                        entry + "@" + str(po.line))
        nocapfailed: List[str] = []
        for f in sorted(set(nocap.keys()) | set(expectednocap.keys())):
            found = sorted(nocap.get(f, []))
            if found != sorted(expectednocap.get(f, [])):
                nocapfailed.append(f)
                print_error(
                    cfilename + ": no-capture proof obligations of " + f
                    + ": expected " + str(sorted(expectednocap.get(f, [])))
                    + ", but found " + str(sorted(nocaplines.get(f, []))))
        if len(nocapfailed) > 0:
            resultmsg = (
                "Failed: no-capture proof obligations of "
                + ", ".join(nocapfailed))

    # number of primary proof obligations at locations that some domain
    # proves unreachable
    expectedunr = testspec.get("expected-unreachable")
    if resultmsg.startswith("Passed") and expectedunr is not None:
        nunr = sum(
            1 for fn in fns for ppo in fn.get_ppos()
            if len(ppo.unreachable_domains) > 0)
        if nunr != expectedunr:
            resultmsg = (
                "Failed: Expected unreachable:" + str(expectedunr)
                + ", but found " + str(nunr))

    # consolidated status of the primary proof obligations
    expectedcons = testspec.get("expected-consolidated", {})
    if resultmsg.startswith("Passed") and len(expectedcons) > 0:
        consoptions = testspec.get("consolidated-options", {})
        cons = ConsolidatedStatus(
            capp,
            closedprogram=consoptions.get("closed-program", False),
            entrypoints=consoptions.get("entry-points", ["main"]))
        conscounts = cons.count(
            [ppo for fn in fns for ppo in fn.get_ppos()])
        for (s, c) in expectedcons.items():
            if conscounts.get(s, 0) != c:
                resultmsg = (
                    "Failed: Expected consolidated " + s + ":" + str(c)
                    + ", but found " + str(conscounts.get(s, 0)))
                break

    # verification report
    expectedvr = testspec.get("expected-verification", {})
    if resultmsg.startswith("Passed") and len(expectedvr) > 0:
        vroptions = testspec.get("consolidated-options", {})
        vr = VerificationReport(
            capp,
            "implementation-defined",
            closedprogram=vroptions.get("closed-program", False),
            entrypoints=vroptions.get("entry-points", ["main"]))
        vrcounts = vr.counts()
        for (s, c) in expectedvr.items():
            if vrcounts.get(s, 0) != c:
                resultmsg = (
                    "Failed: Expected verification " + s + ":" + str(c)
                    + ", but found " + str(vrcounts.get(s, 0)))
                break

    # text of the FINDINGS section, including the caveat on open proof
    # obligations and missing information
    expectedfindings = testspec.get("expected-findings")
    if resultmsg.startswith("Passed") and expectedfindings is not None:
        vroptions = testspec.get("consolidated-options", {})
        vr = VerificationReport(
            capp,
            "implementation-defined",
            closedprogram=vroptions.get("closed-program", False),
            entrypoints=vroptions.get("entry-points", ["main"]))
        found = findings_tostring(
            vr.findings(), results=vr.results(),
            boundary=vr.boundary()).split("\n")
        if found != expectedfindings:
            diffs = [
                i for i in range(max(len(found), len(expectedfindings)))
                if i >= len(found) or i >= len(expectedfindings)
                or found[i] != expectedfindings[i]]
            i = diffs[0]
            print_error(
                cfilename + ": FINDINGS line " + str(i + 1) + ": expected\n  "
                + (expectedfindings[i] if i < len(expectedfindings) else "(none)")
                + "\nbut found\n  "
                + (found[i] if i < len(found) else "(none)"))
            resultmsg = (
                "Failed: FINDINGS text differs at line " + str(i + 1))

    return resultmsg


def regression_test_file(args: argparse.Namespace) -> NoReturn:

    # arguments
    cfilename: str = args.cfilename

    if not has_test(cfilename):
        print_error("File " + cfilename + " not found")
        exit(1)

    print(run_regression_test_file(get_test(cfilename)))

    exit(0)


def regression_run_tests(args: argparse.Namespace) -> NoReturn:

    # arguments
    loglevel: str = args.loglevel

    lines: List[str] = []
    for test in get_tests():
        if test.get("status", "pass") == "fail":
            continue
        lines.append(run_regression_test_file(test, loglevel=loglevel))

    print("\n".join(lines))

    exit(0)
