# Copyright 2026 Google LLC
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

"""Tests for tink.cc.pybind.prf."""

from absl.testing import absltest
from absl.testing import parameterized

from tink.cc.pybind import tink_bindings
from tink.proto import aes_cmac_prf_pb2
from tink.proto import common_pb2
from tink.proto import hkdf_prf_pb2
from tink.proto import hmac_prf_pb2
from tink.proto import tink_pb2

_AES_CMAC_PRF_TYPE_URL = 'type.googleapis.com/google.crypto.tink.AesCmacPrfKey'
_HMAC_PRF_TYPE_URL = 'type.googleapis.com/google.crypto.tink.HmacPrfKey'
_HKDF_PRF_TYPE_URL = 'type.googleapis.com/google.crypto.tink.HkdfPrfKey'

_INT32_MAX = (1 << 31) - 1
_UINT32_MAX = (1 << 32) - 1
_INT64_MIN = -(1 << 63)
_INT64_MAX = (1 << 63) - 1
_UINT64_MAX = (1 << 64) - 1


def setUpModule():
  tink_bindings.register()


class _IntSubclass(int):
  pass


class _BytesSubclass(bytes):
  pass


class _CustomInt:

  def __int__(self):
    return 16


class _CustomIndex:

  def __index__(self):
    return 16


def _new_prf(prf_kind: str) -> tink_bindings.Prf:
  if prf_kind == 'hkdf_sha256':
    key_format = hkdf_prf_pb2.HkdfPrfKeyFormat(
        params=hkdf_prf_pb2.HkdfPrfParams(hash=common_pb2.SHA256),
        key_size=32,
    )
    type_url = _HKDF_PRF_TYPE_URL
  elif prf_kind == 'hkdf_sha512':
    key_format = hkdf_prf_pb2.HkdfPrfKeyFormat(
        params=hkdf_prf_pb2.HkdfPrfParams(hash=common_pb2.SHA512),
        key_size=32,
    )
    type_url = _HKDF_PRF_TYPE_URL
  elif prf_kind == 'hmac_sha256':
    key_format = hmac_prf_pb2.HmacPrfKeyFormat(
        params=hmac_prf_pb2.HmacPrfParams(hash=common_pb2.SHA256),
        key_size=32,
    )
    type_url = _HMAC_PRF_TYPE_URL
  elif prf_kind == 'hmac_sha512':
    key_format = hmac_prf_pb2.HmacPrfKeyFormat(
        params=hmac_prf_pb2.HmacPrfParams(hash=common_pb2.SHA512),
        key_size=64,
    )
    type_url = _HMAC_PRF_TYPE_URL
  elif prf_kind == 'aes_cmac':
    key_format = aes_cmac_prf_pb2.AesCmacPrfKeyFormat(key_size=32)
    type_url = _AES_CMAC_PRF_TYPE_URL
  else:
    raise ValueError(f'Unsupported prf_kind: {prf_kind}')

  key_template = tink_pb2.KeyTemplate(
      type_url=type_url,
      value=key_format.SerializeToString(),
      output_prefix_type=tink_pb2.RAW,
  )
  key_manager = tink_bindings.PrfKeyManager.from_cc_registry(type_url)
  key_data = key_manager.new_key_data(key_template.SerializeToString())
  return key_manager.primitive(key_data)


class PrfPybindTest(parameterized.TestCase):

  @parameterized.named_parameters(
      ('hkdf_sha256', 'hkdf_sha256', 255 * 32),
      ('hkdf_sha512', 'hkdf_sha512', 255 * 64),
      ('hmac_sha256', 'hmac_sha256', 32),
      ('hmac_sha512', 'hmac_sha512', 64),
      ('aes_cmac', 'aes_cmac', 16),
  )
  def test_compute_valid_lengths_and_bounds(self, prf_kind, max_len):
    prf_primitive = _new_prf(prf_kind)

    self.assertEqual(prf_primitive.compute(b'input_data', 0), b'')
    self.assertEqual(prf_primitive.compute(b'', 0), b'')

    out_small = prf_primitive.compute(b'input_data', 16)
    self.assertLen(out_small, 16)
    self.assertEqual(
        prf_primitive.compute(input_data=b'input_data', output_length=16),
        out_small,
    )

    out_empty_input = prf_primitive.compute(b'', 16)
    self.assertLen(out_empty_input, 16)
    self.assertNotEqual(out_empty_input, out_small)

    out_max = prf_primitive.compute(b'input_data', max_len)
    self.assertLen(out_max, max_len)
    self.assertTrue(out_max.startswith(out_small))

    with self.assertRaises(tink_bindings.PythonTinkException):
      prf_primitive.compute(b'input_data', max_len + 1)

  @parameterized.named_parameters(
      ('hkdf_sha256', 'hkdf_sha256'),
      ('hkdf_sha512', 'hkdf_sha512'),
      ('hmac_sha256', 'hmac_sha256'),
      ('aes_cmac', 'aes_cmac'),
  )
  def test_compute_preserves_embedded_nul_bytes(self, prf_kind):
    prf_primitive = _new_prf(prf_kind)
    out_empty = prf_primitive.compute(b'', 16)
    out_nul = prf_primitive.compute(b'\x00', 16)
    out_embedded_nul = prf_primitive.compute(b'abc\x00def', 16)
    out_prefix = prf_primitive.compute(b'abc', 16)

    self.assertNotEqual(out_empty, out_nul)
    self.assertNotEqual(out_embedded_nul, out_prefix)

  @parameterized.named_parameters(
      ('hkdf_sha256', 'hkdf_sha256'),
      ('hkdf_sha512', 'hkdf_sha512'),
      ('hmac_sha256', 'hmac_sha256'),
      ('aes_cmac', 'aes_cmac'),
  )
  def test_compute_accepts_int_and_bytes_subclasses(self, prf_kind):
    prf_primitive = _new_prf(prf_kind)
    expected = prf_primitive.compute(b'subclass_input', 16)
    actual = prf_primitive.compute(
        _BytesSubclass(b'subclass_input'), _IntSubclass(16)
    )
    self.assertEqual(actual, expected)
    self.assertIs(type(actual), bytes)

  @parameterized.product(
      prf_kind=('hkdf_sha256', 'hkdf_sha512', 'hmac_sha256', 'aes_cmac'),
      output_length=(
          _INT32_MAX + 1,
          _INT32_MAX + 17,
          _UINT32_MAX,
          1 << 32,
          (1 << 32) + 16,
          (1 << 32) + 32,
          (1 << 32) + 8160,
          _INT64_MAX,
          1 << 63,
          _UINT64_MAX,
          1 << 64,
          1 << 100,
      ),
  )
  def test_compute_rejects_output_length_exceeding_int32_max(
      self, prf_kind, output_length
  ):
    prf_primitive = _new_prf(prf_kind)
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException,
        'INVALID_ARGUMENT.*exceeds maximum supported size',
    ):
      prf_primitive.compute(b'input_data', output_length)

  @parameterized.named_parameters(
      ('hmac_sha256', 'hmac_sha256'),
      ('aes_cmac', 'aes_cmac'),
  )
  def test_compute_int32_max_delegates_to_underlying_prf(self, prf_kind):
    prf_primitive = _new_prf(prf_kind)
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException,
        'INVALID_ARGUMENT.*PRF only supports outputs up to',
    ):
      prf_primitive.compute(b'input_data', _INT32_MAX)

  @parameterized.product(
      prf_kind=('hkdf_sha256', 'hkdf_sha512', 'hmac_sha256', 'aes_cmac'),
      output_length=(
          -1,
          -16,
          -(1 << 31),
          _INT64_MIN,
          _INT64_MIN - 1,
          -(1 << 100),
      ),
  )
  def test_compute_rejects_negative_output_length(
      self, prf_kind, output_length
  ):
    prf_primitive = _new_prf(prf_kind)
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException,
        'INVALID_ARGUMENT.*non-negative',
    ):
      prf_primitive.compute(b'input_data', output_length)

  @parameterized.named_parameters(
      ('bool_true', True),
      ('bool_false', False),
      ('none', None),
      ('float_exact', 16.0),
      ('float_fraction', 16.5),
      ('str', '16'),
      ('bytes', b'16'),
      ('custom_dunder_int', _CustomInt()),
      ('custom_dunder_index', _CustomIndex()),
  )
  def test_compute_rejects_non_int_output_length(self, bad_output_length):
    prf_primitive = _new_prf('hkdf_sha256')
    with self.assertRaises(TypeError):
      prf_primitive.compute(b'input_data', bad_output_length)

  @parameterized.named_parameters(
      ('none', None),
      ('str', 'input_data'),
      ('bytearray', bytearray(b'input_data')),
      ('int', 123),
  )
  def test_compute_rejects_non_bytes_input_data(self, bad_input):
    prf_primitive = _new_prf('hkdf_sha256')
    with self.assertRaises(TypeError):
      prf_primitive.compute(bad_input, 16)

  def test_unbound_compute_rejects_none_self(self):
    with self.assertRaises(TypeError):
      tink_bindings.Prf.compute(None, b'input_data', 16)


if __name__ == '__main__':
  absltest.main()
