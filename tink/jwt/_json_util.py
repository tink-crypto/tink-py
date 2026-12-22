# Copyright 2021 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Defines an Invalid JWT Error."""

import json
import math
from typing import Any

from tink.jwt import _jwt_error


def json_dumps(json_data: Any) -> str:
  """Does the same as json.dumps, but rejects NaN and infinite numbers."""
  try:
    return json.dumps(json_data, separators=(',', ':'), allow_nan=False)
  except ValueError as e:
    raise _jwt_error.JwtInvalidError(
        'NaN and infinite numbers are not valid in JSON') from e


def _validate_str(value: str) -> None:
  """Uses encode('utf8') to check if value is a valid string."""
  _ = value.encode('utf8')


def _validate_value(value: Any) -> None:
  """Validates strings in a JSON object value."""
  # We don't need to check strings inside dicts, because json.loads will call
  # _dict_with_validation for these.
  if isinstance(value, str):
    _validate_str(value)
  if isinstance(value, list):
    for item in value:
      _validate_value(item)


def _reject_constant(name: str) -> None:
  """Rejects NaN, Infinity and -Infinity, which are not part of JSON."""
  raise _jwt_error.JwtInvalidError(
      'Failed to parse JSON string, invalid number %s' % name)


def _parse_float(text: str) -> float:
  """Parses a JSON number, rejecting those that overflow to infinity."""
  value = float(text)
  if not math.isfinite(value):
    raise _jwt_error.JwtInvalidError(
        'Failed to parse JSON string, number out of range')
  return value


def _dict_with_validation(pairs):
  """Validates pairs and returns a dict."""
  keys = set()
  for key, value in pairs:
    _validate_str(key)
    if key in keys:
      raise _jwt_error.JwtInvalidError(
          'Failed to parse JSON string, duplicated key')
    keys.add(key)
    _validate_value(value)
  return dict(pairs)


def json_loads(json_text: str) -> Any:
  """Does the same as json.loads, but with some additional validation."""
  try:
    return json.loads(
        json_text,
        object_pairs_hook=_dict_with_validation,
        parse_constant=_reject_constant,
        parse_float=_parse_float)
  except RecursionError:
    raise _jwt_error.JwtInvalidError(
        'Failed to parse JSON string, too many recursions')
  except UnicodeEncodeError:
    raise _jwt_error.JwtInvalidError('invalid character')
  except ValueError:
    # JSONDecodeError, or an integer with more digits than int() converts.
    raise _jwt_error.JwtInvalidError('Failed to parse JSON string')
