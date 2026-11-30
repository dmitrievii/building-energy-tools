"""Shared global report chrome; captured scientific content remains immutable."""
from .translator import tr
from .ui import PAGE_MESSAGES

def msg(key,locale="en",**fields):
    return tr("report.global."+key,locale=locale,**fields)

def chapter_label(canonical,locale):
    from ..p6_report_structure import CHAPTERS
    if locale=="en":return canonical
    page=next((page for page,name in CHAPTERS.items() if name==canonical),canonical)
    return tr(PAGE_MESSAGES[page],locale=locale) if page in PAGE_MESSAGES else canonical

def preset_label(value,locale):
    keys={"Custom selection":"custom","Architectural climate study":"architectural","Climate overview":"overview_preset","Passive design":"passive_preset","HVAC & engineering":"hvac_preset","All standard diagrams":"all_preset"}
    return msg(keys[value],locale) if value in keys else value
