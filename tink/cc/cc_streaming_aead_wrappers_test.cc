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

#include "gtest/gtest.h"
#include "absl/status/status.h"
#include "absl/status/statusor.h"
#include "absl/strings/string_view.h"
#include "tink/input_stream.h"
#include "tink/output_stream.h"
#include "tink/random_access_stream.h"
#include "tink/streaming_aead.h"
#include "tink/cc/test_util.h"

namespace crypto {
namespace tink {
namespace {

using crypto::tink::test::DummyStreamingAead;

class NullStreamReturningStreamingAead : public StreamingAead {
 public:
  absl::StatusOr<std::unique_ptr<OutputStream>> NewEncryptingStream(
      std::unique_ptr<OutputStream> /*ciphertext_destination*/,
      absl::string_view /*associated_data*/) const override {
    return std::unique_ptr<OutputStream>(nullptr);
  }

  absl::StatusOr<std::unique_ptr<InputStream>> NewDecryptingStream(
      std::unique_ptr<InputStream> /*ciphertext_source*/,
      absl::string_view /*associated_data*/) const override {
    return std::unique_ptr<InputStream>(nullptr);
  }

  absl::StatusOr<std::unique_ptr<RandomAccessStream>>
  NewDecryptingRandomAccessStream(
      std::unique_ptr<RandomAccessStream> /*ciphertext_source*/,
      absl::string_view /*associated_data*/) const override {
    return std::unique_ptr<RandomAccessStream>(nullptr);
  }
};

TEST(CcStreamingAeadWrappersTest, BasicNewCcEncryptingStream) {
  DummyStreamingAead dummy_saead = DummyStreamingAead("Some streaming AEAD");
  std::unique_ptr<PythonFileObjectAdapter> output =
      std::make_unique<test::TestWritableObject>();

  auto result =
      NewCcEncryptingStream(&dummy_saead, "associated data", std::move(output));

  EXPECT_TRUE(result.status().ok());
}

TEST(CcStreamingAeadWrappersTest, NewCcEncryptingStreamNullStreamingAead) {
  std::shared_ptr<PythonFileObjectAdapter> output =
      std::make_shared<test::TestWritableObject>();

  auto result =
      NewCcEncryptingStream(nullptr, "associated data", std::move(output));

  EXPECT_EQ(result.status().code(), absl::StatusCode::kInvalidArgument);
}

TEST(CcStreamingAeadWrappersTest, NewCcEncryptingStreamNullDestination) {
  DummyStreamingAead dummy_saead = DummyStreamingAead("Some streaming AEAD");

  auto result = NewCcEncryptingStream(&dummy_saead, "associated data", nullptr);

  EXPECT_EQ(result.status().code(), absl::StatusCode::kInvalidArgument);
}

TEST(CcStreamingAeadWrappersTest, NewCcEncryptingStreamNullReturnedStream) {
  NullStreamReturningStreamingAead null_saead;
  std::shared_ptr<PythonFileObjectAdapter> output =
      std::make_shared<test::TestWritableObject>();

  auto result =
      NewCcEncryptingStream(&null_saead, "associated data", std::move(output));

  EXPECT_EQ(result.status().code(), absl::StatusCode::kInternal);
}

TEST(CcStreamingAeadWrappersTest, BasicNewCcDecryptingStream) {
  DummyStreamingAead dummy_saead = DummyStreamingAead("Some streaming AEAD");
  std::unique_ptr<PythonFileObjectAdapter> input =
      std::make_unique<test::TestReadableObject>("data");

  auto result =
      NewCcDecryptingStream(&dummy_saead, "associated data", std::move(input));

  EXPECT_TRUE(result.status().ok());
}

TEST(CcStreamingAeadWrappersTest, NewCcDecryptingStreamNullStreamingAead) {
  std::shared_ptr<PythonFileObjectAdapter> input =
      std::make_shared<test::TestReadableObject>("data");

  auto result =
      NewCcDecryptingStream(nullptr, "associated data", std::move(input));

  EXPECT_EQ(result.status().code(), absl::StatusCode::kInvalidArgument);
}

TEST(CcStreamingAeadWrappersTest, NewCcDecryptingStreamNullSource) {
  DummyStreamingAead dummy_saead = DummyStreamingAead("Some streaming AEAD");

  auto result = NewCcDecryptingStream(&dummy_saead, "associated data", nullptr);

  EXPECT_EQ(result.status().code(), absl::StatusCode::kInvalidArgument);
}

TEST(CcStreamingAeadWrappersTest, NewCcDecryptingStreamNullReturnedStream) {
  NullStreamReturningStreamingAead null_saead;
  std::shared_ptr<PythonFileObjectAdapter> input =
      std::make_shared<test::TestReadableObject>("data");

  auto result =
      NewCcDecryptingStream(&null_saead, "associated data", std::move(input));

  EXPECT_EQ(result.status().code(), absl::StatusCode::kInternal);
}

}  // namespace
}  // namespace tink
}  // namespace crypto
