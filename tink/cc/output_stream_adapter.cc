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

#include "tink/cc/output_stream_adapter.h"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>

#include "absl/log/check.h"
#include "absl/status/status.h"
#include "absl/status/statusor.h"
#include "absl/strings/string_view.h"

namespace crypto {
namespace tink {

absl::StatusOr<int64_t> OutputStreamAdapter::Write(absl::string_view data) {
  if (stream_ == nullptr) {
    return absl::FailedPreconditionError("OutputStream must be non-null");
  }
  if (data.size() > static_cast<size_t>(std::numeric_limits<int64_t>::max())) {
    return absl::InvalidArgumentError("Data too large to write");
  }
  size_t written = 0;
  while (written < data.size()) {
    void* buffer = nullptr;
    auto next_result = stream_->Next(&buffer);
    if (!next_result.ok()) return next_result.status();
    int available = next_result.value();
    if (available < 0) {
      return absl::InternalError(
          "OutputStream::Next() returned negative byte count");
    }
    if (available == 0) continue;
    if (buffer == nullptr) {
      return absl::InternalError("OutputStream::Next() returned null buffer");
    }
    size_t remaining = data.size() - written;
    int write_count = static_cast<int>(
        std::min<size_t>(static_cast<size_t>(available), remaining));
    memcpy(buffer, data.data() + written, write_count);
    if (write_count < available) stream_->BackUp(available - write_count);
    written += static_cast<size_t>(write_count);
  }
  CHECK(written == data.size());
  return static_cast<int64_t>(written);
}

absl::Status OutputStreamAdapter::Close() {
  if (stream_ == nullptr) {
    return absl::FailedPreconditionError("OutputStream must be non-null");
  }
  return stream_->Close();
}

}  // namespace tink
}  // namespace crypto
