"""Thesis generation: schema, context, prompts, generator."""

from .generate import generate_thesis
from .schema import Thesis

__all__ = ["generate_thesis", "Thesis"]
