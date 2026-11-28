# -*- coding: utf-8 -*-
"""
Aethel UI Logic Utilities.
"""

SELF_HOSTED_PREFIXES = ("sh/ollama/", "sh/")


def is_self_hosted(model: str) -> bool:
    return model.startswith("sh/")


def self_hosted_model(model: str) -> str:
    for prefix in SELF_HOSTED_PREFIXES:
        if model.startswith(prefix):
            return model[len(prefix):]
    return model
