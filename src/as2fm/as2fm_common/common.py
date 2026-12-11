# Copyright (c) 2024 - for information on the respective copyright owner
# see the NOTICE file

# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at

#     http://www.apache.org/licenses/LICENSE-2.0

# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Common functionalities used throughout the toolchain.
"""

import re
from dataclasses import dataclass
from typing import Dict, MutableSequence, Type, Union, get_args

from lxml.etree import _Comment as XmlComment
from lxml.etree import _Element as XmlElement

from as2fm.as2fm_common.array_type import is_valid_array
from as2fm.as2fm_common.types import ValidJaniTypes, ValidPlainScxmlTypes

# Small number used for float comparison.
EPSILON = 1e-3

TIME_UNITS: Dict[str, int] = {
    "s": 1,
    "ms": 1_000,
    "us": 1_000_000,
    "ns": 1_000_000_000,
}


def convert_time_between_units(
    time: Union[int, float], from_unit: str, to_unit: str
) -> Union[int, float]:
    """
    Convert a time value from one unit to another.

    If `time` is an int, the conversion is expected to be exact (e.g. converting whole
    periods or timestamps) and the result is returned as an int; an inexact conversion
    raises an assertion error. If `time` is a float (e.g. a fractional time interval), the
    scaled value is returned as-is, with no exactness requirement.

    :param time: The time value to convert, expressed in `from_unit`.
    :param from_unit: The unit `time` is expressed in.
    :param to_unit: The unit to convert `time` to.
    :return: The converted time value, expressed in `to_unit`.
    """
    assert from_unit in TIME_UNITS, f"Unit {from_unit} not supported."
    assert to_unit in TIME_UNITS, f"Unit {to_unit} not supported."
    if from_unit == to_unit:
        return time
    new_time = time * TIME_UNITS[to_unit] / TIME_UNITS[from_unit]
    if isinstance(time, int):
        assert int(new_time) == new_time, f"Conversion from {from_unit} to {to_unit} is not exact."
        return int(new_time)
    return new_time


@dataclass(frozen=True)
class ModelTimeStep:
    """
    A time type, with both the step and the unit the step is expressed in.
    """

    step: int
    unit: str

    def __post_init__(self):
        assert self.unit in TIME_UNITS, f"Unit {self.unit} not supported."
        assert self.step > 0, f"The model time step must be positive, got {self.step}."


def remove_namespace(tag: str) -> str:
    """
    If a tag has a namespace, remove it.

    e.g. {http://www.w3.org/2005/07/scxml}transition -> transition

    :param tag: The tag to remove the namespace from.
    :return: The tag without the namespace.
    """
    if "}" in tag:
        tag_wo_ns = tag.split("}")[-1]
    else:
        tag_wo_ns = tag
    return tag_wo_ns


def is_comment(element: XmlElement) -> bool:
    """
    Check if an element is a comment.

    :param element: The element to check.
    :return: True if the element is a comment, False otherwise.
    """
    return isinstance(element, XmlComment) or "function Comment" in str(element)


def value_to_type(value: ValidPlainScxmlTypes) -> Type[ValidJaniTypes]:
    """Return the type of a python object (to be a jani value)."""
    if isinstance(value, MutableSequence):
        return MutableSequence
    elif isinstance(value, (int, float, bool)):
        return type(value)
    else:
        raise ValueError(f"Unsupported value type {type(value)} for {value}.")


def cast_str_to_type(value: str, target_type: Type[ValidPlainScxmlTypes]) -> ValidPlainScxmlTypes:
    """
    Cast a string to a specified SCXML type.

    :param value: The string value to cast.
    :param target_type: The target type to cast to.
    :return: The value cast to the target type.
    """
    if target_type is bool:
        return string_as_bool(value)
    if target_type in (int, float, str):
        return target_type(value)
    # MutableSequence is left out for now, as parsing from string requires ast (not used in common)
    raise ValueError(f"Unsupported target type {target_type}.")


def string_as_bool(value_str: str) -> bool:
    """
    Special case for boolean conversion for configuration parameters.
    """
    assert value_str in ("true", "false"), f"Invalid bool string: {value_str} != 'true'/'false'"
    return value_str == "true"


def is_valid_variable_name(var_name: str) -> bool:
    """
    Check if a string can represent a variable name in JANI and SCXML.

    This differs from the string.isidentifier() python function, since we allow more possibilities:
    * A variable name must start with a character or an underscore;
    * Can continue with any number of alphanumerical values plus (. - _);
    * Must finish with an alphanumerical value.
    Alternatively, a variable name can be a single character.
    """
    return re.match(r"^[a-zA-Z_][a-zA-Z0-9._-]*[a-zA-Z0-9]$|^[a-zA-Z]$", var_name) is not None


def get_default_expression_for_type(field_type: Type[ValidPlainScxmlTypes]) -> ValidPlainScxmlTypes:
    """Generate a default expression for a field type."""
    assert field_type in get_args(
        ValidPlainScxmlTypes
    ), f"Error: Unsupported SCXML data type {field_type}."
    if field_type is MutableSequence:
        return []
    if field_type is str:
        return ""
    else:
        return field_type()


def value_to_string_expr(value: ValidPlainScxmlTypes) -> str:
    """Takes a python object and returns it as a (SCXML compatible) string."""
    if isinstance(value, MutableSequence):
        assert is_valid_array(value), f"Found invalid input array {value}."
        # Expect value to be a list, so casting to string is enough.
        return str(value)
    elif isinstance(value, bool):
        return str(value).lower()
    elif isinstance(value, (int, float)):
        return str(value)
    elif isinstance(value, str):
        # Make sure to correctly escape quotes
        value = value.replace("'", r"\'")
        # Add quotes around the value, to make it a valid JS string
        return f"'{value}'"
    else:
        raise ValueError(f"Unsupported value type {type(value)}.")
