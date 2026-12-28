# Copyright 2019 Google LLC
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
"""Tests for tink.python.tink.integration.aws_kms_client."""

import os
import tempfile
from unittest import mock

from absl.testing import absltest
from absl.testing import parameterized
import boto3
from botocore import exceptions

import tink
from tink import aead
from tink import core
from tink.integration import awskms
from tink.integration.awskms import _aws_kms_client
from tink.proto import tink_pb2
from tink.testing import helper


CREDENTIAL_PATH = os.path.join(
    helper.tink_py_testdata_path(), 'aws/credentials.ini'
)

KEY_URI = (
    'aws-kms://arn:aws:kms:us-east-2:235739564943:key/'
    '3ee50705-5a82-4f5b-9753-05c4f473922f'
)

# An alias for KEY_URI.
KEY_ALIAS_URI = (
    'aws-kms://arn:aws:kms:us-east-2:235739564943:alias/'
    'unit-and-integration-testing'
)

KEY_URI_2 = (
    'aws-kms://arn:aws:kms:us-east-2:235739564943:key/'
    'b3ca2efd-a8fb-47f2-b541-7e20f8c5cd11'
)

GCP_KEY_URI = (
    'gcp-kms://projects/tink-test-infrastructure/locations/global/'
    'keyRings/unit-and-integration-testing/cryptoKeys/aead-key'
)


class AwsKmsClientTest(absltest.TestCase):

  def test_has_aws_key_uri_format_is_true_for_valid_key_uri(self):
    self.assertTrue(_aws_kms_client._has_aws_key_uri_format(KEY_URI))
    self.assertTrue(_aws_kms_client._has_aws_key_uri_format(KEY_ALIAS_URI))
    self.assertTrue(_aws_kms_client._has_aws_key_uri_format(KEY_URI_2))

  def test_has_aws_key_uri_format_is_false_for_invalid_key_uri(self):
    # a GCP key URI is not a valid AWS key URI.
    self.assertFalse(_aws_kms_client._has_aws_key_uri_format(GCP_KEY_URI))
    # key URI is case sensitive
    self.assertFalse(
        _aws_kms_client._has_aws_key_uri_format(
            'aws-kms://arn:AWS:kms:us-east-2:235739564943:key/'
            '3ee50705-5a82-4f5b-9753-05c4f473922f'
        )
    )

  def test_key_uri_to_key_arn(self):
    self.assertEqual(
        _aws_kms_client._key_uri_to_key_arn(
            'aws-kms://arn:aws:kms:us-east-2:235739564943:key/'
            '3ee50705-5a82-4f5b-9753-05c4f473922f'
        ),
        'arn:aws:kms:us-east-2:235739564943:key/'
        '3ee50705-5a82-4f5b-9753-05c4f473922f',
    )

  def test_get_region_from_key_arn(self):
    self.assertEqual(
        _aws_kms_client._get_region_from_key_arn(
            'arn:aws:kms:us-east-2:235739564943:key/'
            '3ee50705-5a82-4f5b-9753-05c4f473922f'
        ),
        'us-east-2',
    )

  def test_client_bound_to_key_uri(self):
    aws_client = awskms.AwsKmsClient(KEY_URI, CREDENTIAL_PATH)

    self.assertEqual(aws_client.does_support(KEY_URI), True)
    self.assertEqual(aws_client.does_support(KEY_ALIAS_URI), False)
    self.assertEqual(aws_client.does_support(KEY_URI_2), False)
    self.assertEqual(aws_client.does_support(GCP_KEY_URI), False)

  def test_client_not_bound_to_key_uri(self):
    aws_client = awskms.AwsKmsClient('', CREDENTIAL_PATH)

    self.assertEqual(aws_client.does_support(KEY_URI), True)
    self.assertEqual(aws_client.does_support(KEY_ALIAS_URI), True)
    self.assertEqual(aws_client.does_support(KEY_URI_2), True)
    self.assertEqual(aws_client.does_support(GCP_KEY_URI), False)

  def test_unbound_new_client_does_the_same_as_aws_kms_client(self):
    # create client that is not bound to a key URI using AwsKmsClient
    want_aws_client = awskms.AwsKmsClient(None, CREDENTIAL_PATH)
    # create client that is not bound to a key URI using new_client
    aws_access_key_id, aws_secret_access_key = _aws_kms_client._parse_config(
        CREDENTIAL_PATH
    )
    boto3_client = boto3.client(
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key,
        region_name='us-east-2',
        service_name='kms',
    )
    aws_client = awskms.new_client(boto3_client=boto3_client)

    self.assertEqual(
        aws_client.does_support(KEY_URI), want_aws_client.does_support(KEY_URI)
    )
    self.assertEqual(
        aws_client.does_support(KEY_ALIAS_URI),
        want_aws_client.does_support(KEY_ALIAS_URI),
    )
    self.assertEqual(
        aws_client.does_support(KEY_URI_2),
        want_aws_client.does_support(KEY_URI_2),
    )
    self.assertEqual(
        aws_client.does_support(GCP_KEY_URI),
        want_aws_client.does_support(GCP_KEY_URI),
    )
    self.assertEqual(
        aws_client.does_support(''), want_aws_client.does_support('')
    )

  def test_bound_new_client_does_the_same_as_aws_kms_client(self):
    # create client that is bound to a key URI using AwsKmsClient
    want_aws_client = awskms.AwsKmsClient(KEY_URI, CREDENTIAL_PATH)
    # create client that is bound to a key URI  using new_client
    aws_access_key_id, aws_secret_access_key = _aws_kms_client._parse_config(
        CREDENTIAL_PATH
    )
    boto3_client = boto3.client(
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key,
        region_name='us-east-2',
        service_name='kms',
    )
    aws_client = awskms.new_client(boto3_client=boto3_client, key_uri=KEY_URI)

    self.assertEqual(
        aws_client.does_support(KEY_URI), want_aws_client.does_support(KEY_URI)
    )
    self.assertEqual(
        aws_client.does_support(KEY_ALIAS_URI),
        want_aws_client.does_support(KEY_ALIAS_URI),
    )
    self.assertEqual(
        aws_client.does_support(KEY_URI_2),
        want_aws_client.does_support(KEY_URI_2),
    )
    self.assertEqual(
        aws_client.does_support(GCP_KEY_URI),
        want_aws_client.does_support(GCP_KEY_URI),
    )
    self.assertEqual(
        aws_client.does_support(''), want_aws_client.does_support('')
    )

  def test_invalid_key_uri(self):
    with self.assertRaises(tink.TinkError):
      awskms.AwsKmsClient(GCP_KEY_URI, CREDENTIAL_PATH)

  def test_client_empty_key_uri(self):
    aws_client = awskms.AwsKmsClient('', CREDENTIAL_PATH)
    self.assertEqual(aws_client.does_support(KEY_URI), True)

  def test_client_invalid_path(self):
    with self.assertRaises(ValueError):
      awskms.AwsKmsClient('', CREDENTIAL_PATH + 'corrupted')

  def test_wrong_credentials_path(self):
    with self.assertRaises(ValueError):
      awskms.AwsKmsClient(KEY_URI, '../credentials.txt')

  def test_parse_valid_credentials_works(self):
    config_file = tempfile.NamedTemporaryFile(delete=False)
    with open(config_file.name, 'w') as f:
      f.write("""
[otherSection]
aws_access_key_id = other_key_id
aws_secret_access_key = other_key

[default]
aws_access_key_id = key_id_123
aws_secret_access_key = key_123""")

    aws_access_key_id, aws_secret_access_key = _aws_kms_client._parse_config(
        config_file.name
    )
    self.assertEqual(aws_access_key_id, 'key_id_123')
    self.assertEqual(aws_secret_access_key, 'key_123')

  def test_parse_credentials_without_key_id_fails(self):
    config_file = tempfile.NamedTemporaryFile(delete=False)
    with open(config_file.name, 'w') as f:
      f.write("""
[default]
aws_secret_access_key = key_123""")
    with self.assertRaises(ValueError):
      _aws_kms_client._parse_config(config_file.name)

  def test_parse_credentials_without_key_fails(self):
    config_file = tempfile.NamedTemporaryFile(delete=False)
    with open(config_file.name, 'w') as f:
      f.write("""
[default]
aws_secret_access_key = key_123""")
    with self.assertRaises(ValueError):
      _aws_kms_client._parse_config(config_file.name)

  def test_parse_credentials_without_default_section_fails(self):
    config_file = tempfile.NamedTemporaryFile(delete=False)
    with open(config_file.name, 'w') as f:
      f.write("""
[otherSection]
aws_access_key_id = other_key_id
aws_secret_access_key = other_key""")
    with self.assertRaises(ValueError):
      _aws_kms_client._parse_config(config_file.name)


class AwsKmsAeadErrorTest(parameterized.TestCase):

  # ClientError is an error response from KMS. BotoCoreError is the base class
  # of the errors raised by botocore itself. Neither is a subclass of the other.
  @parameterized.named_parameters(
      (
          'client_error',
          exceptions.ClientError(
              {'Error': {'Code': 'AccessDeniedException', 'Message': 'denied'}},
              'Operation',
          ),
      ),
      (
          'endpoint_connection_error',
          exceptions.EndpointConnectionError(endpoint_url='https://kms'),
      ),
      (
          'read_timeout_error',
          exceptions.ReadTimeoutError(endpoint_url='https://kms'),
      ),
      ('no_credentials_error', exceptions.NoCredentialsError()),
  )
  def test_boto_errors_are_raised_as_tink_error(self, error):
    boto3_client = mock.Mock()
    boto3_client.encrypt.side_effect = error
    boto3_client.decrypt.side_effect = error
    kms_aead = awskms.new_client(boto3_client=boto3_client).get_aead(KEY_URI)

    with self.assertRaises(tink.TinkError) as encrypt_context:
      kms_aead.encrypt(b'plaintext', b'associated_data')
    self.assertIs(encrypt_context.exception.__cause__, error)
    with self.assertRaises(tink.TinkError) as decrypt_context:
      kms_aead.decrypt(b'ciphertext', b'associated_data')
    self.assertIs(decrypt_context.exception.__cause__, error)

  def test_wrapped_aead_tries_next_key_if_kms_is_unreachable(self):
    aead.register()
    unreachable = mock.Mock()
    unreachable.decrypt.side_effect = exceptions.EndpointConnectionError(
        endpoint_url='https://kms'
    )
    reachable = mock.Mock()
    reachable.decrypt.return_value = {'Plaintext': b'plaintext'}

    pset = core.PrimitiveSet(aead.Aead)
    for key_id, boto3_client in ((1, unreachable), (2, reachable)):
      kms_aead = awskms.new_client(boto3_client=boto3_client).get_aead(KEY_URI)
      key = tink_pb2.Keyset.Key(
          key_id=key_id,
          status=tink_pb2.ENABLED,
          output_prefix_type=tink_pb2.RAW,
      )
      pset.set_primary(pset.add_primitive(kms_aead, key))
    wrapped_aead = core.Registry.wrap(pset, aead.Aead)

    self.assertEqual(
        wrapped_aead.decrypt(b'ciphertext', b'associated_data'), b'plaintext'
    )
    unreachable.decrypt.assert_called_once()


if __name__ == '__main__':
  absltest.main()
