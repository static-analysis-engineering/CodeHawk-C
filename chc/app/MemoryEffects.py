# ------------------------------------------------------------------------------
# CodeHawk C Analyzer
# ------------------------------------------------------------------------------
# The MIT License (MIT)
#
# Copyright (c) 2026 Aarno Labs LLC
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
"""Whole-program inference of functions that never deallocate memory.

A function f *preserves all memory* (never deallocates memory, directly or
transitively) if it has no inline assembly and every call instruction in its
body is

- a direct call to a library function whose summary (cchsummaries.jar) has a
  preserves-all-memory or functional side effect,
- a direct call to an application function that preserves all memory, or
- an indirect call through a function pointer stored in a struct field that the
  global contract declares as preserving all memory
  (ga name="indirect-call-preserves-all-memory" field="...").

The set is computed as the greatest fixpoint over the call graph (start with all
application functions, repeatedly remove functions that have a disqualifying
call). This is sound for the property "no execution of f reaches a
deallocating call": any execution that deallocates must, along its call chain,
reach a disqualifying call site in a function that is therefore removed, and
removal propagates to all its (transitive) callers.

Library calls without a summary, indirect calls without an assumption, and
library functions whose summary lacks the side effect (free, realloc, ...)
disqualify the caller.

Functions are identified by name, as in the analyzer. Functions with the same
name (static functions in different files) are merged: the name preserves all
memory only if all of them do. A name that denotes an application function in
one file and a function outside the application in another file does not
preserve all memory.

Limits: the library summaries are read from cchsummaries.jar; summaries that
replace them in globaldefs.xml (library-function-summaries) are not taken into
account. The side effect in a summary is trusted as it is (e.g., the summary
of fclose has preserves-all-memory, so that closing a stream does not count as
deallocation).

The result is written to memory_effects.xml in the contract directory, where
the OCaml analyzer reads it (CCHFileContract.global_contract#is_inferred_pam).
"""

import os
import xml.etree.ElementTree as ET
import zipfile

from typing import Dict, List, Optional, Set, Tuple, TYPE_CHECKING

from chc.util.Config import Config
from chc.util.loggingutil import chklogger

if TYPE_CHECKING:
    from chc.app.CApplication import CApplication
    from chc.app.CExp import CExp
    from chc.app.CFunction import CFunction
    from chc.app.CInstr import CCallInstr
    from chc.app.COffset import COffset
    from chc.app.CStmt import CStmt


PAM_TAGS = ("preserves-all-memory", "functional")


class LibrarySummaries:
    """Index of function summaries in cchsummaries.jar (by function name)."""

    def __init__(self, jarpath: str) -> None:
        self.jarpath = jarpath
        self._index: Optional[Dict[str, List[str]]] = None
        self._cache: Dict[str, bool] = {}

    @property
    def index(self) -> Dict[str, List[str]]:
        if self._index is None:
            self._index = {}
            with zipfile.ZipFile(self.jarpath) as z:
                for name in z.namelist():
                    if name.endswith(".xml") and "/" in name:
                        fname = os.path.basename(name)[:-4]
                        self._index.setdefault(fname, []).append(name)
        return self._index

    def preserves_all_memory(self, fname: str) -> bool:
        """True if every summary for fname declares preserves-all-memory or
        functional (no summary: False)."""

        if fname in self._cache:
            return self._cache[fname]
        entries = self.index.get(fname, [])
        result = len(entries) > 0
        with zipfile.ZipFile(self.jarpath) as z:
            for entry in entries:
                root = ET.fromstring(z.read(entry))
                found = False
                for se in root.iter("sideeffect"):
                    for apply in se.iter("apply"):
                        children = list(apply)
                        if len(children) > 0 and children[0].tag in PAM_TAGS:
                            found = True
                result = result and found
        self._cache[fname] = result
        return result


def _strip_casts(e: "CExp") -> "CExp":
    while e.is_caste:
        e = e.exp  # type: ignore
    return e


def _last_field_name(offset: "COffset") -> Optional[str]:
    name = None
    while offset.has_offset():
        if offset.is_field:
            name = offset.fieldname  # type: ignore
        offset = offset.offset  # type: ignore
    return name


def _fptr_field_name(callee: "CExp") -> Optional[str]:
    """Name of the struct field holding the function pointer for a call
    (fp)(...) or (*fp)(...) where fp is a field lval (e.g., strm->bzalloc;
    CIL represents the call as (*(*strm).bzalloc)(...))."""

    e = _strip_casts(callee)
    if not e.is_lval:
        return None
    lval = e.lval  # type: ignore
    if lval.lhost.is_mem and not lval.offset.has_offset():
        inner = _strip_casts(lval.lhost.exp)  # type: ignore
        if inner.is_lval:
            return _last_field_name(inner.lval.offset)  # type: ignore
        return None
    return _last_field_name(lval.offset)


def _direct_callee_name(instr: "CCallInstr") -> Optional[str]:
    """Name of the function called by a direct call; None for a call through
    a function pointer (CIL represents these as a call of a dereference; a
    call of a variable that does not have function type is treated the same
    way)."""

    callee = _strip_casts(instr.callee)
    if not callee.is_lval:
        return None
    lval = callee.lval  # type: ignore
    if not lval.lhost.is_var or lval.offset.has_offset():
        return None
    try:
        vinfo = instr.cfun.cfundecls.get_varinfo(lval.lhost.vid)
        if not vinfo.vtype.expand().is_function:
            return None
    except Exception as e:
        chklogger.logger.warning(
            "Memory effects: callee %s of %s is treated as a function pointer: %s",
            lval.lhost.name, instr.cfun.name, str(e))
        return None
    return lval.lhost.name


def _asm_line(stmt: "CStmt") -> Optional[int]:
    """Line number of the first inline assembly instruction in the statement
    (None if there is none)."""

    if stmt.is_instrs_stmt:
        for i in stmt.instrs:  # type: ignore
            if i.is_asm:
                return i.location.line
        return None
    for s in stmt.stmts.values():
        line = _asm_line(s)
        if line is not None:
            return line
    return None


class CallInfo:

    def __init__(self, kind: str, name: str, line: int) -> None:
        self.kind = kind    # "app" | "library" | "indirect"
        self.name = name    # callee name (direct) or field name (indirect)
        self.line = line


def infer_preserves_all_memory(
        capp: "CApplication",
        indirect_pam_fields: List[str],
        summaries: Optional[LibrarySummaries] = None
) -> Tuple[Set[str], Dict[str, str]]:
    """Returns (set of function names that preserve all memory,
    reasons why the other functions do not)."""

    if summaries is None:
        summaries = LibrarySummaries(Config().summaries)

    # application functions by name, the names defined in each file, and the
    # names with a definition that is visible in the other files
    appfns: Dict[str, List["CFunction"]] = {}
    filefns: Dict[str, Set[str]] = {}
    extfns: Set[str] = set()

    def addfn(fn: "CFunction") -> None:
        appfns.setdefault(fn.name, []).append(fn)
        filefns.setdefault(fn.cfile.name, set()).add(fn.name)
        if not fn.svar.is_static:
            extfns.add(fn.name)

    capp.iter_functions(addfn)

    reasons: Dict[str, str] = {}

    for (name, fns) in appfns.items():
        for fn in fns:
            asmline = _asm_line(fn.sbody)
            if asmline is not None:
                reasons[name] = (
                    "inline assembly (line " + str(asmline) + ")")

    calls: Dict[str, List[CallInfo]] = {name: [] for name in appfns}
    for instr in capp.get_callinstrs():
        caller = instr.cfun.name
        if caller not in calls:
            continue
        line = instr.location.line
        cname = _direct_callee_name(instr)
        if cname is None:
            callee = _strip_casts(instr.callee)
            calls[caller].append(
                CallInfo("indirect", _fptr_field_name(callee) or str(callee), line))
        elif (cname in filefns.get(instr.cfun.cfile.name, set())
              or cname in extfns):
            calls[caller].append(CallInfo("app", cname, line))
        else:
            calls[caller].append(CallInfo("library", cname, line))
            if cname in appfns and cname not in reasons:
                # static in another file: the name is not unique
                reasons[cname] = (
                    "name also denotes a function outside the application ("
                    + "called in " + caller + ", line " + str(line) + ")")

    # base disqualifications (independent of the fixpoint)
    for f, cl in calls.items():
        if f in reasons:
            continue
        for c in cl:
            if c.kind == "indirect":
                if c.name not in indirect_pam_fields:
                    reasons[f] = (
                        "indirect call through " + c.name
                        + " (line " + str(c.line) + ")")
                    break
            elif c.kind == "library":
                if not summaries.preserves_all_memory(c.name):
                    reasons[f] = (
                        "library call " + c.name + " (line " + str(c.line)
                        + ") may deallocate or has no summary")
                    break

    pam: Set[str] = set(calls.keys()) - set(reasons.keys())

    # greatest fixpoint over application callees
    changed = True
    while changed:
        changed = False
        for f in sorted(pam):
            for c in calls[f]:
                if c.kind == "app" and c.name not in pam:
                    pam.discard(f)
                    reasons[f] = (
                        "calls " + c.name + " (line " + str(c.line)
                        + ") which may deallocate")
                    changed = True
                    break

    return (pam, reasons)


def save_memory_effects(
        contractpath: str,
        pam: Set[str],
        reasons: Dict[str, str],
        indirect_pam_fields: List[str]) -> str:
    if not os.path.isdir(contractpath):
        os.makedirs(contractpath)
    root = ET.Element("codehawk-memory-effects")
    me = ET.SubElement(root, "memory-effects")
    me.set("indirect-pam-fields", ",".join(indirect_pam_fields))
    for f in sorted(set(pam) | set(reasons.keys())):
        fnode = ET.SubElement(me, "function")
        fnode.set("name", f)
        if f in pam:
            fnode.set("preserves-all-memory", "yes")
        else:
            fnode.set("preserves-all-memory", "no")
            fnode.set("reason", reasons[f])
    filename = os.path.join(contractpath, "memory_effects.xml")
    ET.indent(root)
    ET.ElementTree(root).write(filename, encoding="UTF-8", xml_declaration=True)
    chklogger.logger.info(
        "Saved memory effects for %d functions (%d preserve all memory) to %s",
        len(pam) + len(reasons), len(pam), filename)
    return filename


def remove_memory_effects(contractpath: str) -> None:
    """Remove the result of an earlier inference from the contract directory,
    so that the analyzer does not use it."""

    filename = os.path.join(contractpath, "memory_effects.xml")
    if os.path.isfile(filename):
        os.remove(filename)
        chklogger.logger.info("Removed %s", filename)


def read_indirect_pam_fields(contractpath: str) -> List[str]:
    """Fields declared in globaldefs.xml with
    <ga name="indirect-call-preserves-all-memory" field="..."/>."""

    result: List[str] = []
    filename = os.path.join(contractpath, "globaldefs.xml")
    if os.path.isfile(filename):
        root = ET.parse(filename).getroot()
        for ga in root.iter("ga"):
            if ga.get("name") == "indirect-call-preserves-all-memory":
                f = ga.get("field")
                if f is not None:
                    result.append(f)
    return result
