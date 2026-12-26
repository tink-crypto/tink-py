// Copyright 2020 Google LLC
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
//
///////////////////////////////////////////////////////////////////////////////

#include "tink/cc/cc_streaming_aead_wrappers.h"

#include <memory>
#include <utility>

#include "absl/memory/memory.h"
#include "absl/status/status.h"
#include "absl/status/statusor.h"
#include "absl/strings/string_view.h"
#include "tink/input_stream.h"
#include "tink/output_stream.h"
#include "tink/cc/output_stream_adapter.h"

namespace crypto {
namespace tink {

absl::StatusOr<std::unique_ptr<OutputStreamAdapter>> NewCcEncryptingStream(
    StreamingAead* streaming_aead, absl::string_view aad,
    std::shared_ptr<PythonFileObjectAdapter> ciphertext_destination) {
  if (streaming_aead == nullptr) {
    return absl::InvalidArgumentError("streaming_aead must be non-null");
  }
  if (ciphertext_destination == nullptr) {
    return absl::InvalidArgumentError(
        "ciphertext_destination must be non-null");
  }

  // Get a destination OutputStream from the destination
  // PythonFileObjectAdapter.
  std::unique_ptr<OutputStream> destination_os =
      std::make_unique<PythonOutputStream>(std::move(ciphertext_destination));

  // Get an EncryptingStream from the destination OutputStream.
  auto result =
      streaming_aead->NewEncryptingStream(std::move(destination_os), aad);
  if (!result.ok()) {
    return result.status();
  }
  if (*result == nullptr) {
    return absl::InternalError(
        "NewEncryptingStream returned a null OutputStream");
  }

  // Get an OutputStreamAdapter from the EncryptingStream
  return std::make_unique<OutputStreamAdapter>(std::move(result.value()));
}

absl::StatusOr<std::unique_ptr<InputStreamAdapter>> NewCcDecryptingStream(
    StreamingAead* streaming_aead, absl::string_view aad,
    std::shared_ptr<PythonFileObjectAdapter> ciphertext_source) {
  if (streaming_aead == nullptr) {
    return absl::InvalidArgumentError("streaming_aead must be non-null");
  }
  if (ciphertext_source == nullptr) {
    return absl::InvalidArgumentError("ciphertext_source must be non-null");
  }

  // Get a source InputStream from the source PythonFileObjectAdapter.
  std::unique_ptr<InputStream> source_os =
      std::make_unique<PythonInputStream>(std::move(ciphertext_source));

  // Get a DecryptingStream from the source InputStream.
  auto result = streaming_aead->NewDecryptingStream(std::move(source_os), aad);
  if (!result.ok()) {
    return result.status();
  }
  if (*result == nullptr) {
    return absl::InternalError(
        "NewDecryptingStream returned a null InputStream");
  }

  // Get an InputStreamAdapter from the DecryptingStream
  return std::make_unique<InputStreamAdapter>(std::move(result.value()));
}

}  // namespace tink
}  // namespace crypto
