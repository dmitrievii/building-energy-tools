"""Locale-specific frontend widget identity with canonical session values.

Opt-in for non-transactional controls. Do not wrap provider forms/callbacks
implicitly: their transaction and widget ownership contracts are independent.
"""
from .locale import get_locale

def localized_key(state, key):
    return f"{key}__i18n_{get_locale(state)}"

def frozen_formatter(choices, format_func):
    """Snapshot labels for this widget registration, including old rerun callbacks.

    A formatter closing over mutable session locale must never reinterpret an
    earlier widget's serialized option labels after a locale switch.
    """
    pairs=tuple((value,format_func(value)) for value in choices)
    def display(value):
        for canonical,label in pairs:
            if value==canonical:
                return label
        return str(value)
    return display

def _commit(state, key, view_key, multiple):
    value=state[view_key]
    state[key]=list(value) if multiple else value

def _seed(state,key,view_key,value):
    # Canonical state is authoritative, including explicit reset and invalid
    # option reconciliation. Never use an old locale's widget value as default.
    if view_key not in state or state[view_key]!=value:
        state[view_key]=value

def localized_selectbox(area,state,label,options,*,key,index=0,format_func=str,**kwargs):
    choices=list(options)
    if "on_change" in kwargs or "args" in kwargs or "kwargs" in kwargs:
        raise TypeError("Transactional callbacks require an explicit widget contract")
    default=choices[index] if choices and index is not None else None
    current=state.get(key,default)
    if current not in choices and not (current is None and index is None):
        current=default
    view_key=localized_key(state,key)
    _seed(state,key,view_key,current)
    result=area.selectbox(label,choices,key=view_key,format_func=frozen_formatter(choices,format_func),
                          on_change=_commit,args=(state,key,view_key,False),**kwargs)
    state[key]=result
    return result

def localized_multiselect(area,state,label,options,*,key,default=None,format_func=str,**kwargs):
    choices=list(options)
    if "on_change" in kwargs or "args" in kwargs or "kwargs" in kwargs:
        raise TypeError("Transactional callbacks require an explicit widget contract")
    current=[v for v in state.get(key,default or []) if v in choices]
    view_key=localized_key(state,key)
    _seed(state,key,view_key,current)
    result=area.multiselect(label,choices,key=view_key,format_func=frozen_formatter(choices,format_func),
                            on_change=_commit,args=(state,key,view_key,True),**kwargs)
    state[key]=list(result)
    return result

def localized_radio(area,state,label,options,*,key,index=0,format_func=str,**kwargs):
    """Radio choices follow the same canonical-state contract as selectboxes."""
    choices=list(options)
    if "on_change" in kwargs or "args" in kwargs or "kwargs" in kwargs:
        raise TypeError("Transactional callbacks require an explicit widget contract")
    default=choices[index] if choices and index is not None else None
    current=state.get(key,default)
    if current not in choices and not (current is None and index is None):
        current=default
    view_key=localized_key(state,key)
    _seed(state,key,view_key,current)
    result=area.radio(label,choices,key=view_key,format_func=frozen_formatter(choices,format_func),
                      on_change=_commit,args=(state,key,view_key,False),**kwargs)
    state[key]=result
    return result
