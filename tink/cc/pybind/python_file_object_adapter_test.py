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
"""Tests for tink.cc.pybind.tink_bindings.PythonFileObjectAdapter."""

import io

from absl.testing import absltest
from absl.testing import parameterized

from tink.proto import aes_gcm_hkdf_streaming_pb2
from tink.proto import common_pb2
from tink.proto import tink_pb2
from tink.cc.pybind import tink_bindings


_AES_GCM_HKDF_TYPE_URL = (
    'type.googleapis.com/google.crypto.tink.AesGcmHkdfStreamingKey'
)


def setUpModule():
  tink_bindings.register()


def _new_streaming_aead():
  key_format = aes_gcm_hkdf_streaming_pb2.AesGcmHkdfStreamingKeyFormat(
      key_size=16,
      params=aes_gcm_hkdf_streaming_pb2.AesGcmHkdfStreamingParams(
          ciphertext_segment_size=4096,
          derived_key_size=16,
          hkdf_hash_type=common_pb2.SHA256,
      ),
  )
  key_template = tink_pb2.KeyTemplate(
      type_url=_AES_GCM_HKDF_TYPE_URL,
      value=key_format.SerializeToString(),
      output_prefix_type=tink_pb2.RAW,
  )
  key_manager = tink_bindings.StreamingAeadKeyManager.from_cc_registry(
      _AES_GCM_HKDF_TYPE_URL
  )
  key_data = key_manager.new_key_data(key_template.SerializeToString())
  return key_manager.primitive(key_data)


class _BytesIOAdapter(tink_bindings.PythonFileObjectAdapter):
  """Valid PythonFileObjectAdapter backed by io.BytesIO."""

  def __init__(self, buf: io.BytesIO, max_write: int | None = None):
    super().__init__()
    self._buf = buf
    self._max_write = max_write
    self.closed = False

  def write(self, data: bytes) -> int:
    if self._max_write is not None:
      data = data[: self._max_write]
    return self._buf.write(data)

  def read(self, size: int) -> bytes:
    data = self._buf.read(size)
    if not data and size > 0:
      raise EOFError('EOF')
    return data

  def close(self) -> None:
    self.closed = True


class _CallbackAdapter(tink_bindings.PythonFileObjectAdapter):
  """Adapter delegating write/read/close to caller-supplied callables."""

  def __init__(self, write_fn=None, read_fn=None, close_fn=None):
    super().__init__()
    self._write_fn = write_fn
    self._read_fn = read_fn
    self._close_fn = close_fn
    self.write_calls = 0
    self.read_calls = 0
    self.close_calls = 0

  def write(self, data: bytes):
    self.write_calls += 1
    if self.write_calls > 10:
      raise RuntimeError('write() called unexpectedly many times')
    if self._write_fn is not None:
      return self._write_fn(data)
    return len(data)

  def read(self, size: int):
    self.read_calls += 1
    if self._read_fn is not None:
      return self._read_fn(size)
    raise EOFError('EOF')

  def close(self) -> None:
    self.close_calls += 1
    if self._close_fn is not None:
      self._close_fn()


class _SuperDelegatingAdapter(tink_bindings.PythonFileObjectAdapter):
  """Subclass that delegates directly to base class methods."""

  def write(self, data: bytes):
    return super().write(data)

  def read(self, size: int):
    return super().read(size)

  def close(self) -> None:
    super().close()


class _SuperCloseOnlyAdapter(tink_bindings.PythonFileObjectAdapter):
  """Subclass with working write() that delegates close() to super()."""

  def write(self, data: bytes) -> int:
    return len(data)

  def close(self) -> None:
    super().close()


class PythonFileObjectAdapterTest(parameterized.TestCase):

  def test_base_write_raises_not_implemented_error(self):
    adapter = tink_bindings.PythonFileObjectAdapter()
    with self.assertRaises(NotImplementedError):
      adapter.write(b'data')

  def test_base_read_raises_not_implemented_error(self):
    adapter = tink_bindings.PythonFileObjectAdapter()
    with self.assertRaises(NotImplementedError):
      adapter.read(16)

  def test_base_close_raises_not_implemented_error(self):
    adapter = tink_bindings.PythonFileObjectAdapter()
    with self.assertRaises(NotImplementedError):
      adapter.close()

  def test_unbound_methods_reject_none_self(self):
    with self.assertRaises(TypeError):
      tink_bindings.PythonFileObjectAdapter.write(None, b'data')
    with self.assertRaises(TypeError):
      tink_bindings.PythonFileObjectAdapter.read(None, 16)
    with self.assertRaises(TypeError):
      tink_bindings.PythonFileObjectAdapter.close(None)

  def test_super_calls_raise_not_implemented_error(self):
    adapter = _SuperDelegatingAdapter()
    with self.assertRaises(NotImplementedError):
      adapter.write(b'data')
    with self.assertRaises(NotImplementedError):
      adapter.read(16)
    with self.assertRaises(NotImplementedError):
      adapter.close()

  def test_super_write_through_cc_trampoline_raises_tink_exception(self):
    cc_sa = _new_streaming_aead()
    adapter = _SuperDelegatingAdapter()
    stream = tink_bindings.new_cc_encrypting_stream(cc_sa, b'aad', adapter)
    stream.write(b'hello')
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException, 'NotImplementedError'
    ):
      stream.close()

  def test_super_close_through_cc_trampoline_raises_tink_exception(self):
    cc_sa = _new_streaming_aead()
    adapter = _SuperCloseOnlyAdapter()
    stream = tink_bindings.new_cc_encrypting_stream(cc_sa, b'aad', adapter)
    stream.write(b'hello')
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException, 'NotImplementedError'
    ):
      stream.close()

  def test_super_read_through_cc_trampoline_raises_tink_exception(self):
    cc_sa = _new_streaming_aead()
    adapter = _SuperDelegatingAdapter()
    stream = tink_bindings.new_cc_decrypting_stream(cc_sa, b'aad', adapter)
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException, 'NotImplementedError'
    ):
      stream.read(16)

  def test_unoverridden_adapter_in_cc_trampoline_raises_unimplemented(self):
    cc_sa = _new_streaming_aead()
    enc_stream = tink_bindings.new_cc_encrypting_stream(
        cc_sa, b'aad', tink_bindings.PythonFileObjectAdapter()
    )
    enc_stream.write(b'hello')
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException, 'UNIMPLEMENTED'
    ):
      enc_stream.close()

    dec_stream = tink_bindings.new_cc_decrypting_stream(
        cc_sa, b'aad', tink_bindings.PythonFileObjectAdapter()
    )
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException, 'UNIMPLEMENTED'
    ):
      dec_stream.read(16)

  @parameterized.named_parameters(
      ('bool_true', lambda data: True, 'non-integer'),
      ('bool_false', lambda data: False, 'non-integer'),
      ('none', lambda data: None, 'non-integer'),
      ('str', lambda data: '5', 'non-integer'),
      ('float', lambda data: 1.5, 'non-integer'),
      ('bytes', lambda data: b'5', 'non-integer'),
      ('negative_one', lambda data: -1, 'out-of-range'),
      ('negative_large', lambda data: -1024, 'out-of-range'),
      ('greater_than_len', lambda data: len(data) + 1, 'out-of-range'),
      ('int32_overflow', lambda data: 2**31, 'out-of-range'),
      ('int64_overflow', lambda data: 2**100, 'out-of-range'),
      ('negative_overflow', lambda data: -(2**100), 'out-of-range'),
  )
  def test_write_rejects_invalid_return_value(self, write_fn, expected_error):
    cc_sa = _new_streaming_aead()
    adapter = _CallbackAdapter(write_fn=write_fn)
    stream = tink_bindings.new_cc_encrypting_stream(cc_sa, b'aad', adapter)
    stream.write(b'plaintext')
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException,
        f'INVALID_ARGUMENT.*{expected_error}',
    ):
      stream.close()
    self.assertEqual(adapter.write_calls, 1)

  @parameterized.named_parameters(
      ('ascii_str', lambda size: 'ciphertext', 'must return bytes'),
      ('utf8_str', lambda size: '\u20ac' * 10, 'must return bytes'),
      ('none', lambda size: None, 'must return bytes'),
      ('int', lambda size: 123, 'must return bytes'),
      ('bytearray', lambda size: bytearray(b'abc'), 'must return bytes'),
      (
          'oversized_bytes',
          lambda size: b'A' * (size + 1),
          'more bytes than requested',
      ),
  )
  def test_read_rejects_invalid_return_value(self, read_fn, expected_error):
    cc_sa = _new_streaming_aead()
    adapter = _CallbackAdapter(read_fn=read_fn)
    stream = tink_bindings.new_cc_decrypting_stream(cc_sa, b'aad', adapter)
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException,
        f'INVALID_ARGUMENT.*{expected_error}',
    ):
      stream.read(16)
    self.assertEqual(adapter.read_calls, 1)

  def test_read_propagates_python_exception_and_eof(self):
    cc_sa = _new_streaming_aead()

    def raise_err(_):
      raise RuntimeError('read boom')

    err_adapter = _CallbackAdapter(read_fn=raise_err)
    err_stream = tink_bindings.new_cc_decrypting_stream(
        cc_sa, b'aad', err_adapter
    )
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException, 'read boom'
    ):
      err_stream.read(16)

    eof_adapter = _CallbackAdapter()
    eof_stream = tink_bindings.new_cc_decrypting_stream(
        cc_sa, b'aad', eof_adapter
    )
    with self.assertRaises(tink_bindings.PythonTinkException):
      eof_stream.read(16)

  def test_write_and_close_propagate_python_exceptions(self):
    cc_sa = _new_streaming_aead()

    def raise_write(_):
      raise RuntimeError('write boom')

    write_adapter = _CallbackAdapter(write_fn=raise_write)
    write_stream = tink_bindings.new_cc_encrypting_stream(
        cc_sa, b'aad', write_adapter
    )
    write_stream.write(b'hello')
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException, 'write boom'
    ):
      write_stream.close()

    def raise_close():
      raise RuntimeError('close boom')

    close_adapter = _CallbackAdapter(close_fn=raise_close)
    close_stream = tink_bindings.new_cc_encrypting_stream(
        cc_sa, b'aad', close_adapter
    )
    close_stream.write(b'hello')
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException, 'close boom'
    ):
      close_stream.close()

  def test_write_rejects_negative_return_on_next_flush(self):
    cc_sa = _new_streaming_aead()
    adapter = _CallbackAdapter(write_fn=lambda _: -1)
    stream = tink_bindings.new_cc_encrypting_stream(cc_sa, b'aad', adapter)
    # Write more than PythonOutputStream's 128 KB internal buffer so Next()
    # flushes via adapter_->Write() before close().
    large_plaintext = b'x' * (140 * 1024)
    with self.assertRaisesRegex(
        tink_bindings.PythonTinkException, 'INVALID_ARGUMENT.*out-of-range'
    ):
      offset = 0
      while offset < len(large_plaintext):
        offset += stream.write(large_plaintext[offset:])
      stream.close()
    self.assertEqual(adapter.write_calls, 1)

  def test_zero_byte_non_blocking_write_and_read_and_subclasses(self):
    class _IntSubclass(int):
      pass

    class _BytesSubclass(bytes):
      pass

    cc_sa = _new_streaming_aead()
    plaintext = b'hello non-blocking'
    aad = b'aad'
    buf = io.BytesIO()
    first_write = [True]

    def write_fn(data: bytes):
      if first_write[0]:
        first_write[0] = False
        return 0
      return _IntSubclass(buf.write(data))

    write_adapter = _CallbackAdapter(write_fn=write_fn)
    enc_stream = tink_bindings.new_cc_encrypting_stream(
        cc_sa, aad, write_adapter
    )
    enc_stream.write(plaintext)
    enc_stream.close()
    self.assertEqual(write_adapter.write_calls, 2)
    self.assertEqual(write_adapter.close_calls, 1)

    buf.seek(0)
    first_read = [True]

    def read_fn(size: int):
      if first_read[0]:
        first_read[0] = False
        return b''
      data = buf.read(size)
      if not data and size > 0:
        raise EOFError('EOF')
      return _BytesSubclass(data)

    read_adapter = _CallbackAdapter(read_fn=read_fn)
    dec_stream = tink_bindings.new_cc_decrypting_stream(
        cc_sa, aad, read_adapter
    )
    chunks = []
    while True:
      try:
        chunk = dec_stream.read(64)
      except tink_bindings.PythonTinkStreamFinishedException:
        break
      chunks.append(chunk)
    self.assertEqual(b''.join(chunks), plaintext)

  def test_round_trip_binary_and_partial_writes(self):
    cc_sa = _new_streaming_aead()
    for plaintext in (b'', b'\x00\x80\xffhello\x00world' * 1000):
      aad = b'\x80aad\x00'
      buf = io.BytesIO()

      write_adapter = _BytesIOAdapter(buf, max_write=17)
      enc_stream = tink_bindings.new_cc_encrypting_stream(
          cc_sa, aad, write_adapter
      )
      offset = 0
      while offset < len(plaintext):
        offset += enc_stream.write(plaintext[offset:])
      enc_stream.close()
      self.assertTrue(write_adapter.closed)

      buf.seek(0)
      read_adapter = _BytesIOAdapter(buf)
      dec_stream = tink_bindings.new_cc_decrypting_stream(
          cc_sa, aad, read_adapter
      )
      chunks = []
      while True:
        try:
          chunk = dec_stream.read(256)
        except tink_bindings.PythonTinkStreamFinishedException:
          break
        chunks.append(chunk)
      self.assertEqual(b''.join(chunks), plaintext)


if __name__ == '__main__':
  absltest.main()
