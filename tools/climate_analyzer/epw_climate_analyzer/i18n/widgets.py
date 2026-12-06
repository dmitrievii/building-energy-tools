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
    # The native default must agree with the canonical selection on first
    # registration, including after a locale switch or a native widget cleanup.
    # An uncommitted frontend default never becomes the scientific choice.
    state[key]=current
    area.selectbox(label,choices,index=choices.index(current) if current in choices else None,
                   key=view_key,format_func=frozen_formatter(choices,format_func),
                   on_change=_commit,args=(state,key,view_key,False),**kwargs)
    return current

def localized_multiselect(area,state,label,options,*,key,default=None,format_func=str,**kwargs):
    choices=list(options)
    if "on_change" in kwargs or "args" in kwargs or "kwargs" in kwargs:
        raise TypeError("Transactional callbacks require an explicit widget contract")
    current=[v for v in state.get(key,default or []) if v in choices]
    view_key=localized_key(state,key)
    _seed(state,key,view_key,current)
    state[key]=list(current)
    area.multiselect(label,choices,default=current,key=view_key,format_func=frozen_formatter(choices,format_func),
                     on_change=_commit,args=(state,key,view_key,True),**kwargs)
    return current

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
    state[key]=current
    area.radio(label,choices,index=choices.index(current) if current in choices else None,
               key=view_key,format_func=frozen_formatter(choices,format_func),
               on_change=_commit,args=(state,key,view_key,False),**kwargs)
    return current

def localized_scalar(area,state,kind,label,*args,key,default,**kwargs):
    """Canonical non-widget scalar; only a user callback commits an edit.

    Register the locale-specific view with an explicit canonical default.
    A disappearing, disabled or newly registered widget cannot silently
    replace the saved preference with the framework's implicit default.
    """
    if any(k in kwargs for k in ("value","on_change","args","kwargs")):
        raise TypeError("Scalar view owns its default and callback")
    current=state.setdefault(key,default)
    view_key=localized_key(state,key)
    # A new view takes its value from the explicit default; do not also
    # write that same widget key through Session State before registration.
    # Existing views still reconcile canonical resets/locale restoration.
    if view_key in state:
        _seed(state,key,view_key,current)
    getattr(area,kind)(label,*args,value=current,key=view_key,
                       on_change=_commit,args=(state,key,view_key,False),**kwargs)
    return current
