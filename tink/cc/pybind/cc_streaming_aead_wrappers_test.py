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

"""Tests for tink.cc.pybind streaming AEAD wrappers and stream adapters."""

import io
from absl.testing import absltest
from tink.proto import aes_gcm_hkdf_streaming_pb2
from tink.proto import common_pb2
from tink.proto import tink_pb2
from tink.cc.pybind import tink_bindings


def setUpModule():
  tink_bindings.register()


class _InMemoryFileObjectAdapter(tink_bindings.PythonFileObjectAdapter):

  def __init__(self, initial_bytes: bytes = b''):
    super().__init__()
    self._buf = io.BytesIO(initial_bytes)

  def write(self, data: bytes) -> int:
    return self._buf.write(data)

  def close(self) -> None:
    pass

  def read(self, size: int) -> bytes:
    data = self._buf.read(size)
    if not data and size > 0:
      raise EOFError()
    return data

  def getvalue(self) -> bytes:
    return self._buf.getvalue()


class CcStreamingAeadWrappersTest(absltest.TestCase):

  def setUp(self):
    super().setUp()
    key_manager = tink_bindings.StreamingAeadKeyManager.from_cc_registry(
        'type.googleapis.com/google.crypto.tink.AesGcmHkdfStreamingKey'
    )
    key_format = aes_gcm_hkdf_streaming_pb2.AesGcmHkdfStreamingKeyFormat(
        key_size=16,
        params=aes_gcm_hkdf_streaming_pb2.AesGcmHkdfStreamingParams(
            ciphertext_segment_size=4096,
            derived_key_size=16,
            hkdf_hash_type=common_pb2.SHA256,
        ),
    )
    key_template = tink_pb2.KeyTemplate(
        type_url=(
            'type.googleapis.com/google.crypto.tink.AesGcmHkdfStreamingKey'
        ),
        value=key_format.SerializeToString(),
    )
    key_data = key_manager.new_key_data(key_template.SerializeToString())
    self.primitive = key_manager.primitive(key_data)

  def test_encrypt_decrypt_roundtrip(self):
    dest = _InMemoryFileObjectAdapter()
    enc_stream = tink_bindings.new_cc_encrypting_stream(
        self.primitive, b'associated_data', dest
    )
    self.assertEqual(enc_stream.write(b'plaintext'), 9)
    enc_stream.close()

    src = _InMemoryFileObjectAdapter(dest.getvalue())
    dec_stream = tink_bindings.new_cc_decrypting_stream(
        self.primitive, b'associated_data', src
    )
    self.assertEqual(dec_stream.read(1024), b'plaintext')
    with self.assertRaises(tink_bindings.PythonTinkStreamFinishedException):
      dec_stream.read(1024)

  def test_new_cc_encrypting_stream_none_primitive_raises_type_error(self):
    dest = _InMemoryFileObjectAdapter()
    with self.assertRaises(TypeError):
      tink_bindings.new_cc_encrypting_stream(None, b'aad', dest)

  def test_new_cc_encrypting_stream_none_destination_raises_type_error(self):
    with self.assertRaises(TypeError):
      tink_bindings.new_cc_encrypting_stream(self.primitive, b'aad', None)

  def test_new_cc_decrypting_stream_none_primitive_raises_type_error(self):
    src = _InMemoryFileObjectAdapter()
    with self.assertRaises(TypeError):
      tink_bindings.new_cc_decrypting_stream(None, b'aad', src)

  def test_new_cc_decrypting_stream_none_source_raises_type_error(self):
    with self.assertRaises(TypeError):
      tink_bindings.new_cc_decrypting_stream(self.primitive, b'aad', None)

  def test_output_stream_adapter_none_self_raises_type_error(self):
    with self.assertRaises(TypeError):
      tink_bindings.OutputStreamAdapter.write(None, b'data')
    with self.assertRaises(TypeError):
      tink_bindings.OutputStreamAdapter.close(None)

  def test_input_stream_adapter_none_self_raises_type_error(self):
    with self.assertRaises(TypeError):
      tink_bindings.InputStreamAdapter.read(None, 10)


if __name__ == '__main__':
  absltest.main()
