"""Narrow deterministic guards for explicit contradictions and formula directives.
These catch known unambiguous forms, not general semantic equivalence or all leaks.
"""
import re

_INSENSITIVE=re.compile(r'\b(?:comparisons|role matching|matching)\s+(?:are\s+|is\s+|must be\s+|should be\s+)?case[- ]insensitive\b',re.I)
_SENSITIVE=re.compile(r'\b(?:comparisons|role matching|matching)\s+(?:are\s+|is\s+|must be\s+|should be\s+)?case[- ]sensitive\b',re.I)
_DIRECT_FORMULA=re.compile(r'\b(?:use|enter|write|paste)(?:\s+(?:the\s+)?formula)?\s*[`"\']?\s*=\s*(?:\$?[A-Z]{1,3}\$?\d+\s*[-+*/^&]|[A-Z_][A-Z0-9_.]*\s*\()',re.I)
def explicit_issues(contract,instruction):
 issues=[]
 # Only the same explicit grammatical subject is compared. Mixed-case contracts are skipped.
 expected=list(_INSENSITIVE.finditer(contract))
 if expected and not _SENSITIVE.search(contract):
  for match in _SENSITIVE.finditer(instruction):
   if re.search(r'\b(?:not|never|avoid)\s*$',instruction[max(0,match.start()-20):match.start()],re.I):continue
   subject=match.group().lower().split('case')[0].strip()
   normalized=lambda s:re.sub(r'\s+(?:are|is|must be|should be)$','',s).strip()
   if any(normalized(x.group().lower().split('case')[0].strip())==normalized(subject) for x in expected):
    issues.append('explicit_case_sensitivity_contradiction');break
 if _DIRECT_FORMULA.search(instruction):issues.append('explicit_solution_formula_directive')
 return issues
