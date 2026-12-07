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
"""Supporting proof obligations related to a single call site."""

import re
import xml.etree.ElementTree as ET

from typing import Callable, cast, Dict, List, Optional, TYPE_CHECKING

import chc.util.xmlutil as UX

import chc.proof.CFunctionPO as PO

from chc.app.CLocation import CLocation
from chc.app.CFileDictionary import CKeyLookupError
from chc.app.IndexManager import FileVarReference

from chc.proof.CFunctionCallsiteSPO import CFunctionCallsiteSPO
from chc.proof.CFunctionPO import po_status
from chc.proof.CProofDependencies import CProofDependencies
from chc.proof.CProofDiagnostic import CProofDiagnostic, SituatedMsg

import chc.util.fileutil as UF
from chc.util.loggingutil import chklogger

if TYPE_CHECKING:
    from chc.api.ApiParameter import APFormal
    from chc.api.STerm import STArgValue, STNumConstant
    from chc.api.XPredicate import XPredicate, XConditional, XRelationalExpr
    from chc.app.CContext import ProgramContext, CfgContext
    from chc.app.CContextDictionary import CContextDictionary
    from chc.app.CExp import CExp
    from chc.app.CFile import CFile
    from chc.app.CFunction import CFunction
    from chc.app.CVarInfo import CVarInfo
    from chc.proof.CFunctionSPOs import CFunctionSPOs
    from chc.proof.CFunctionProofs import CFunctionProofs
    from chc.proof.CFunPODictionary import CFunPODictionary


class CallsiteTarget:

    def __init__(self, cproofs: "CFunctionProofs", xnode: ET.Element) -> None:
        self.xnode = xnode
        self._cproofs = cproofs

    @property
    def cproofs(self) -> "CFunctionProofs":
        return self._cproofs

    @property
    def cfile(self) -> "CFile":
        return self.cproofs.cfile

    def has_callee(self) -> bool:
        return "ivinfo" in self.xnode.attrib

    @property
    def callee(self) -> "CVarInfo":
        if self.has_callee():
            return self.cfile.declarations.read_xml_varinfo(self.xnode)
        else:
            raise UF.CHCError("Call target does not have a callee")

    def has_callee_exp(self) -> bool:
        return "iexp" in self.xnode.attrib

    @property
    def callee_exp(self) -> "CExp":
        if self.has_callee_exp():
            return self.cfile.dictionary.read_xml_exp(self.xnode)
        else:
            raise UF.CHCError("Call target does not have a callee expression")

    def has_callees(self) -> bool:
        return "icallee" in self.xnode.attrib

    @property
    def callees(self) -> List["CVarInfo"]:
        if "icallees" in self.xnode.attrib:
            xicallees = self.xnode.get("icallees")
            if xicallees is not None:
                return [
                    self.cfile.declarations.get_varinfo(int(i))
                    for i in xicallees.split(",")]
            else:
                raise UF.CHCError("Inconsistent icallees element")
        else:
            raise UF.CHCError("Call target does not have resolved callees")


class CFunctionCallsiteSPOs:
    """Represents the supporting proof obligations associated with a call site."""

    def __init__(self, cproofs: "CFunctionProofs", xnode: ET.Element) -> None:
        self._cproofs = cproofs
        self.xnode = xnode
        self._calltarget: Optional[CallsiteTarget] = None
        self._iargs: Optional[List[int]] = None
        self._callargs: Optional[List["CExp"]] = None
        self._spos: Optional[Dict[int, List[CFunctionCallsiteSPO]]] = None
        self._postassumes: Optional[List[int]] = None
        self._sideassumes: Optional[List[int]] = None
        self._icallees: Optional[List[int]] = None
        self._callees: Optional[List["CVarInfo"]] = None
        '''
        if "ivinfo" in xnode.attrib:
            self.callee = self.cfile.declarations.read_xml_varinfo(xnode)
        else:
            self.callee = None
        # indirect call
        if "iexp" in xnode.attrib:
            self.callee_exp = self.cfile.declarations.dictionary.read_xml_exp(xnode)
        else:
            self.callee_exp = None
        # resolved targets from indirect call
        if "icallees" in xnode.attrib:
            self.icallees = xnode.get("icallees")
            self.callees = [
                self.cfile.declarations.get_varinfo(int(i))
                for i in self.icallees.split(",")
            ]
        else:
            self.icallees = None
            self.callees = None

        # supporting proof obligations and post condition assumptions
        self.spos = {}  # api-id -> CFunctionCallsiteSPO
        self.postassumes = []  # xpredicate id's

        # arguments to the call
        self.iargs = xnode.get("iargs")
        if self.iargs == "":
            self.args = []
        else:
            self.args = [
                self.cfile.declarations.dictionary.get_exp(int(i))
                for i in self.iargs.split(",")
            ]
        self._initialize(xnode)
        '''

    @property
    def calltarget(self) -> CallsiteTarget:
        if self._calltarget is None:
            self._calltarget = CallsiteTarget(self.cproofs, self.xnode)
        return self._calltarget

    @property
    def iargs(self) -> List[int]:
        if self._iargs is None:
            xargs = self.xnode.get("iargs")
            if xargs is None:
                self._iargs = []
            elif xargs == "":
                self._iargs = []
            else:
                self._iargs = [int(i) for i in xargs.split(",")]
        return self._iargs

    @property
    def call_arguments(self) -> List["CExp"]:
        if self._callargs is None:
            self._callargs = [
                self.cfile.dictionary.get_exp(i) for i in self.iargs]
        return self._callargs

    @property
    def cproofs(self) -> "CFunctionProofs":
        return self._cproofs

    @property
    def cfile(self) -> "CFile":
        return self.cproofs.cfile

    @property
    def cfun(self) -> "CFunction":
        return self.cproofs.cfun

    @property
    def podictionary(self) -> "CFunPODictionary":
        return self.cfun.podictionary

    @property
    def header(self) -> str:
        return self.xnode.get("header", "")

    @property
    def context(self) -> "ProgramContext":
        return self.contextdictionary.read_xml_context(self.xnode)

    @property
    def location(self) -> "CLocation":
        return self.cfile.declarations.read_xml_location(self.xnode)

    @property
    def contextdictionary(self) -> "CContextDictionary":
        return self.cfile.contextdictionary

    @property
    def spos(self) -> Dict[int, List[CFunctionCallsiteSPO]]:
        if self._spos is None:
            self._spos = {}
            xanode = self.xnode.find("api-conditions")
            if xanode is not None:
                for p in xanode.findall("api-c"):
                    xapid = p.get("iapi")
                    if xapid is not None:
                        self._spos[int(xapid)] = []
                        for xpo in p.findall("po"):
                            spotype = self.podictionary.read_xml_spo_type(xpo)
                            deps = CProofDependencies(self.cproofs, xpo)
                            status = po_status[xpo.get("s", "o")]
                            xexpl = xpo.find("e")
                            expl = (
                                None if xexpl is None
                                else SituatedMsg(self.cfun.cdictionary, xexpl))
                            diagnostic = CProofDiagnostic(self.cproofs, xpo.find("d"))
                            self._spos[int(xapid)].append(
                                CFunctionCallsiteSPO(
                                    self.cproofs,
                                    spotype,
                                    status,
                                    deps,
                                    expl,
                                    diagnostic))
        return self._spos

    @property
    def postassumes(self) -> List[int]:
        if self._postassumes is None:
            self._postassumes = []
            xpost = self.xnode.find("post-assumes")
            if xpost is not None:
                xipcs = xpost.get("iipcs")
                if xipcs is not None:
                    self._postassumes = [int(x) for x in xipcs.split(",")]
        return self._postassumes

    @property
    def sideassumes(self) -> List[int]:
        """Side-effect guarantees of the callee (xpredicate indices)
        distributed to this call site (inferred captures, analyzer issue
        #79)."""
        if self._sideassumes is None:
            self._sideassumes = []
            xside = self.xnode.find("side-assumes")
            if xside is not None:
                xipcs = xside.get("iipcs")
                if xipcs is not None:
                    self._sideassumes = [int(x) for x in xipcs.split(",")]
        return self._sideassumes

    @property
    def is_indirect_call(self) -> bool:
        return self.calltarget.has_callee_exp()

    @property
    def is_direct_call(self) -> bool:
        return self.calltarget.has_callee()

    def has_callee(self) -> bool:
        return self.calltarget.has_callee()

    @property
    def callee(self) -> "CVarInfo":
        return self.calltarget.callee

    def has_callee_exp(self) -> bool:
        return self.calltarget.has_callee_exp()

    @property
    def icallees(self) -> List[int]:
        """Indices of indirect calls."""

        if self._icallees is None:
            icallees = self.xnode.get("icallees")
            if icallees is None:
                self._icallees = []
            else:
                self._icallees = [int(i) for i in icallees.split(",")]
        return self._icallees

    @property
    def callees(self) -> List["CVarInfo"]:
        """Resolved indirect call targets."""

        if self._callees is None:
            self._callees = [
                self.cfile.declarations.get_varinfo(i) for i in self.icallees]
        return self._callees

    @property
    def callee_exp(self) -> "CExp":
        return self.calltarget.callee_exp

    @property
    def line(self) -> int:
        return self.location.line

    @property
    def cfgcontext(self) -> "CfgContext":
        return self.context.cfg_context

    def update(self) -> None:
        """Update the spo's associated with the call site."""

        if not self.has_callee():
            chklogger.logger.warning(
                "missing callee in %s - %s", self.cfile.name, self.cfun.name)
            return

        # retrieve callee information
        if self.header.startswith("lib:"):
            return

        filevar = FileVarReference(self.cfile.index, self.callee.vid)
        calleefun = self.cfile.capp.resolve_vid_function(filevar)
        if calleefun is None:
            chklogger.logger.warning(
                "missing external function in %s - %s: %s",
                self.cfile.name, self.cfun.name, self.callee.vname)
            return

        # retrieve callee's api assumptions and substitute parameters by
        # arguments
        api = calleefun.api
        calleefile = calleefun.cfile
        if len(api.api_assumptions) > 0:
            pars = api.parameters
            vids = api.formal_vids
            subst = {}
            if len(pars) == len(self.call_arguments):
                substitutions = zip(vids, self.call_arguments)
                for (vid, arg) in substitutions:
                    subst[vid] = arg
            else:
                chklogger.logger.warning(
                    "number of arguments (%s) is not the same as the number "
                    + "of parameters (%s) in call to %s in function %s "
                    + "in file %s",
                    str(len(self.call_arguments)),
                    str(len(pars)),
                    calleefun.name,
                    self.cfun.name,
                    self.cfile.name)
                return
            if len(api.api_assumptions) > 0:
                '''
                if (
                    calleefile.has_file_contracts()
                    and calleefile.index != self.cfile.index
                ):
                    gvarinfos = calleefile.contracts.globalvariables.values()
                    for othergvar in gvarinfos:
                        othervid = othergvar.gvinfo.vid
                        thisvid = self.cfile.capp.convert_vid(
                            calleefile.index, othervid, self.cfile.index
                        )
                        if thisvid is None:
                            gvid = self.cfile.capp.indexmanager.get_gvid(
                                calleefile.index, othervid
                            )
                            gvarinfo = self.cfile.capp.declarations.get_varinfo(gvid)
                            gvarname = gvarinfo.vname + "__" + str(gvid) + "__"
                            gvartyp = othergvar.gvinfo.vtype.get_opaque_type()
                            thisvtypeix = self.cfile.declarations.dictionary.index_typ(
                                gvartyp
                            )
                            thisvinfoix = (
                                self.cfile.declarations.make_opaque_global_varinfo(
                                    gvid, gvarname, thisvtypeix
                                )
                            )
                            thisvinfo = self.cfile.declarations.get_varinfo(thisvinfoix)
                            logging.warning(
                                self.cfile.name
                                + ": "
                                + self.cfun.name
                                + " call to "
                                + calleefun.name
                                + " ("
                                + str(calleefun.cfile.name)
                                + "): global api variable "
                                + othergvar.gvinfo.vname
                                + " (gvid:"
                                + str(gvid)
                                + ")"
                                + " converted to opaque variable"
                                + " (vinfo-ix:"
                                + str(thisvinfoix)
                                + ")"
                            )
                        else:
                            thisvinfo = self.cfile.declarations.get_global_varinfo(
                                thisvid
                            )
                            if thisvinfo is None:
                                logging.warning(
                                    self.cfile.name
                                    + ": "
                                    + self.cfun.name
                                    + " call to "
                                    + calleefun.name
                                    + " ("
                                    + str(calleefun.cfile.name)
                                    + "): global api variable "
                                    + othergvar.gvinfo.vname
                                    + " not found"
                                )
                                return
                        expindex = (
                            self.cfile.declarations.dictionary.varinfo_to_exp_index(
                                thisvinfo
                            )
                        )
                        subst[othervid] = self.cfile.declarations.dictionary.get_exp(
                            expindex
                        )
                '''
            calleeexported = (
                calleefun.name
                in calleefile.externalcontracts.exported_functions)
            for a in api.api_assumptions.values():
                if a.id in self.spos:
                    continue
                if a.isfile:
                    continue  # file_level assumption
                if calleeexported and a.iscontract:
                    # declared precondition of an exported function: checked
                    # by a primary proof obligation at this call site
                    continue
                try:
                    pid = self.cfile.predicatedictionary.index_predicate(
                        a.predicate, subst=subst
                    )
                    apiid = a.id
                    self.spos[apiid] = []
                    ictxt = self.contextdictionary.index_context(self.context)
                    iloc = self.cfile.declarations.index_location(self.location)
                    ispotype = self.podictionary.index_spo_type(
                        ["cs"], [iloc, ictxt, pid, apiid]
                    )
                    spotype = self.cfun.podictionary.get_spo_type(ispotype)
                    self.spos[apiid].append(
                        CFunctionCallsiteSPO(self.cproofs, spotype))
                except CKeyLookupError as e:
                    chklogger.logger.warning(
                        "%s: %s call to %s (%s) request datastructure condition "
                        + "for %s for key %s to handle assumption",
                        self.cfile.name,
                        self.cfun.name,
                        calleefun.name,
                        str(calleefun.cfile.name),
                        str(a.predicate),
                        str(e.ckey))
                except LookupError as e:
                    chklogger.logger.warning(
                        "%s: %s call to %s (%s) request datastruction condition "
                        + "for %s: %s to handle api assumption",
                        self.cfile.name,
                        self.cfun.name,
                        calleefun.name,
                        str(calleefun.cfile.name),
                        str(a.predicate),
                        str(e))
                except Exception as e:
                    chklogger.logger.warning(
                        "%s: %s call to %s (%s): unable to create spo for "
                        + "assumption %s: %s",
                        self.cfile.name,
                        self.cfun.name,
                        calleefun.name,
                        str(calleefun.cfile.name),
                        str(a),
                        str(e))

    def distribute_post_guarantees(self) -> None:
        """Set the post-assumptions of this call site to the postconditions
        of the callee: those of its contract and the postcondition
        guarantees inferred by the analyzer (e.g., return == arg, return
        ranges, return == (*arg).f).

        The list is rebuilt (every round), so that a guarantee that is no
        longer inferred for the callee is not assumed at the call site.
        The inferred guarantees hold for the implementation of the callee
        under its api assumptions, which are the supporting proof
        obligations of this call site.
        """

        if self.header.startswith("lib:"):
            return
        if not self.has_callee():
            return
        filevar = FileVarReference(self.cfile.index, self.callee.vid)
        calleefun = self.cfile.capp.resolve_vid_function(filevar)
        if calleefun is None:
            return
        posts: List["XPredicate"] = []
        if calleefun.cfile.has_function_contract(calleefun.name):
            fcontract = calleefun.cfile.get_function_contract(calleefun.name)
            if fcontract is not None:
                posts.extend(fcontract.postconditions.values())
        try:
            posts.extend(calleefun.api.postcondition_guarantees.values())
        except UF.CHCError as e:
            chklogger.logger.info(
                "No postcondition guarantees distributed from %s: %s",
                calleefun.name, str(e))
        newassumes: List[int] = []
        for p in posts:
            iipc = self.cfile.interfacedictionary.index_xpredicate(p)
            if iipc not in newassumes:
                newassumes.append(iipc)
        # call terms f(..) in the postconditions of the callee, including
        # those of its declaration in this file (attributes, as used by the
        # analyzer for an external function): the values of f for constant
        # arguments, as ground facts f(c) == v
        texts = [str(p) for p in posts]
        xcontract = self.cfile.externalcontracts.contracts.get(calleefun.name)
        if xcontract is not None:
            texts.extend(xcontract.postconditions)
        # the postconditions checked at the return sites of the callee
        # (attribute contract of a function defined in the caller's file)
        try:
            cifd = calleefun.cfile.interfacedictionary
            for rs in calleefun.proofs.spos.returnsite_spos.values():
                for ipc in rs.spos:
                    texts.append(str(cifd.get_xpredicate(ipc)))
        except UF.CHCError as e:
            chklogger.logger.info(
                "No return-site postconditions of %s: %s",
                calleefun.name, str(e))
        for iipc in self._const_function_facts(texts):
            if iipc not in newassumes:
                newassumes.append(iipc)
        if sorted(newassumes) != sorted(self.postassumes):
            chklogger.logger.info(
                "Distribute postconditions of %s to call site in %s: %s",
                calleefun.name,
                self.cfun.name,
                ", ".join(str(p) for p in posts))
        self.postassumes[:] = newassumes

    def _const_function_facts(self, texts: List[str]) -> List[int]:
        """Ground facts f(c) == v, indexed in this file's interface
        dictionary, for each function f whose name appears applied in texts
        (f(...)), that is an application function with one parameter, is
        const (const-function side-effect guarantee: its result depends only
        on its argument), and has the postcondition guarantees
        implies(arg_1 == c, return == v) (inferred by evaluation of f for the
        case constants of a switch). Only for a const function is a call term
        f(t) well-formed (one value, independent of state and time)."""

        names = set()
        for t in texts:
            names.update(re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\(", t))
        result: List[int] = []
        ifd = self.cfile.interfacedictionary
        for name in sorted(names):
            # the definition of f in the application (the declaration of f
            # need not be in this file: CIL removes unused declarations);
            # skipped if not unique (static functions with the same name)
            defs = [
                cf.get_function_by_name(name)
                for cf in self.cfile.capp.cfiles
                if cf.has_function_by_name(name)]
            if len(defs) != 1:
                continue
            fn = defs[0]
            try:
                sideeffects = fn.api.sideeffect_guarantees.values()
                guarantees = fn.api.postcondition_guarantees.values()
            except UF.CHCError:
                continue
            if not any(g.is_const_function for g in sideeffects):
                continue
            if len(fn.formals) != 1:
                continue
            for g in guarantees:
                if not g.is_conditional:
                    continue
                g = cast("XConditional", g)
                guard = g.guard
                pred = g.predicate
                if not (guard.is_relational_expr and pred.is_relational_expr):
                    continue
                guard = cast("XRelationalExpr", guard)
                pred = cast("XRelationalExpr", pred)
                if guard.op != "eq" or pred.op != "eq":
                    continue
                if not (guard.term1.is_arg_value
                        and guard.term2.is_num_constant
                        and pred.term1.is_return_value
                        and pred.term2.is_num_constant):
                    continue
                guard_term1 = cast("STArgValue", guard.term1)
                guard_term2 = cast("STNumConstant", guard.term2)
                pred_term2 = cast("STNumConstant", pred.term2)
                if not guard_term1.parameter.is_formal:
                    continue
                guard_term1_param = cast("APFormal", guard_term1.parameter)
                if not guard_term1_param.parameter_index == 1:
                    continue
                c = guard_term2.constantvalue
                v = pred_term2.constantvalue
                ic = ifd.mk_s_term(["ic", str(c)], [])
                iv = ifd.mk_s_term(["ic", str(v)], [])
                icall = ifd.mk_s_term(["cl", name], [ic])
                ifact = ifd.mk_xpredicate(["x", "eq"], [icall, iv])
                if ifact not in result:
                    result.append(ifact)
        return result

    def distribute_sideeffect_guarantees(self) -> None:
        """Add the side-effect guarantees of the callee to the side-effect
        assumptions of this call site.

        The side-effect guarantees, recorded by the analyzer for a function
        that is not exported, are the inferred captures(i, C) (XCaptures),
        from its capture proof obligations, when they are all safe (none) or
        only return sinks are open (ret), the callers' proof obligations that
        use them depend on them; and functional (XFunctional, modifies
        nothing) for a write-free function (a syntactic check, which does not
        change over the rounds); const-function for a write-free function
        whose result depends only on its arguments (also syntactic); and
        preserves-value of a location addressed
        by an argument, inferred from the invariants at all return statements
        of the callee. Captures are a side effect (a property of the
        execution), not a postcondition on the state after the call.
        """

        if self.header.startswith("lib:"):
            return
        if not self.has_callee():
            return
        filevar = FileVarReference(self.cfile.index, self.callee.vid)
        calleefun = self.cfile.capp.resolve_vid_function(filevar)
        if calleefun is None:
            return
        try:
            guarantees = calleefun.api.sideeffect_guarantees.values()
        except UF.CHCError as e:
            chklogger.logger.info(
                "No guarantees distributed from %s: %s", calleefun.name, str(e))
            return
        for g in guarantees:
            if (
                    g.is_captures
                    or g.is_functional
                    or g.is_const_function
                    or g.is_preserves_value):
                iipc = self.cfile.interfacedictionary.index_xpredicate(g)
                if iipc not in self.sideassumes:
                    chklogger.logger.info(
                        "Distribute side-effect guarantee %s of %s to call "
                        + "site in %s",
                        str(g), calleefun.name, self.cfun.name)
                    self.sideassumes.append(iipc)

    def collect_post_assumes(self) -> None:
        """Collect postconditions from callee's contract and add as assume."""

        if self.header.startswith("lib:"):
            return
        if not self.has_callee():
            return
        # retrieve callee information
        filevar = FileVarReference(self.cfile.index, self.callee.vid)
        calleefun = self.cfile.capp.resolve_vid_function(filevar)
        if calleefun is None:
            return

        chklogger.logger.info(
            "Collect call-site post assumes from %s", calleefun.cfile.name)
        # retrieve postconditions from the contract of the callee
        if calleefun.cfile.has_function_contract(calleefun.name):
            fcontract = calleefun.cfile.get_function_contract(calleefun.name)
            if fcontract is not None:
                chklogger.logger.info(
                    "Collect call-site post assumes from contract for %s",
                    calleefun.name)
                for p in fcontract.postconditions.values():
                    iipc = self.cfile.interfacedictionary.index_xpredicate(p)
                    if iipc not in self.postassumes:
                        self.postassumes.append(iipc)
        else:
            chklogger.logger.info(
                "No function contract found for %s", calleefun.name)

    def get_context_string(self):
        return self.context.context_strings()

    def iter(self, f: Callable[[CFunctionCallsiteSPO], None]) -> None:
        for id in self.spos:
            for spo in self.spos[id]:
                f(spo)

    def get_spo(self, id: int) -> CFunctionCallsiteSPO:
        for apiid in self.spos:
            for spo in self.spos[apiid]:
                if spo.po_index == id:
                    return spo
        raise UF.CHCError("Call site spos does not include id " + str(id))

    def has_spo(self, id: int) -> bool:
        for apiid in self.spos:
            for spo in self.spos[apiid]:
                if spo.po_index == id:
                    return True
        return False

    def write_xml(self, cnode: ET.Element) -> None:
        # write location
        self.cfile.declarations.write_xml_location(cnode, self.location)
        self.cfile.contextdictionary.write_xml_context(cnode, self.context)
        if self.header != "":
            cnode.set("header", self.header)

        # write information about the callee
        if self.has_callee():
            self.cfile.declarations.write_xml_varinfo(cnode, self.callee)
        if self.has_callee_exp():
            self.cfile.declarations.dictionary.write_xml_exp(cnode, self.callee_exp)
        if len(self.icallees) > 0:
            cnode.set("icallees", ",".join(str(i) for i in self.icallees))
        cnode.set("iargs", ",".join(str(i) for i in self.iargs))

        # write api assumptions associated with the callee at the call site
        oonode = ET.Element("api-conditions")
        for apiid in self.spos:
            apinode = ET.Element("api-c")
            apinode.set("iapi", str(apiid))
            for spo in self.spos[apiid]:
                onode = ET.Element("po")
                spo.write_xml(onode)
                apinode.append(onode)
            oonode.append(apinode)
        cnode.append(oonode)

        # write assumptions about the post conditions of the callee
        if len(self.postassumes) > 0:
            panode = ET.Element("post-assumes")
            panode.set("iipcs", ",".join([str(i) for i in sorted(self.postassumes)]))
            cnode.append(panode)

        # write assumptions about the side effects of the callee
        if len(self.sideassumes) > 0:
            sanode = ET.Element("side-assumes")
            sanode.set(
                "iipcs", ",".join([str(i) for i in sorted(self.sideassumes)]))
            cnode.append(sanode)

    '''
    def _initialize(self, xnode):
        # read in api assumptions associated with the call site
        oonode = xnode.find("api-conditions")
        if oonode is not None:
            for p in oonode.findall("api-c"):
                apiid = int(p.get("iapi"))
                self.spos[apiid] = []
                for po in p.findall("po"):
                    spotype = self.cfun.podictionary.read_xml_spo_type(po)
                    deps = None
                    status = po_status[po.get("s", "o")]
                    deps = PO.get_dependencies(self, po)
                    expl = None
                    enode = po.find("e")
                    if enode is not None:
                        expl = enode.get("txt")
                    diag = None
                    dnode = po.find("d")
                    if dnode is not None:
                        diag = PO.get_diagnostic(dnode)
                    self.spos[apiid].append(
                        CFunctionCallsiteSPO(self, spotype, status, deps, expl, diag)
                    )

        # read in assumptions about the post conditions of the callee
        ppnode = xnode.find("post-assumes")
        if ppnode is not None:
            self.postassumes = [int(x) for x in ppnode.get("iipcs").split(",")]
    '''
