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
#include <cstdint>
#include <limits>
#include <memory>
#include <sstream>
#include <string>
#include <utility>

#include "gmock/gmock.h"
#include "gtest/gtest.h"
#include "absl/memory/memory.h"
#include "absl/status/status.h"
#include "absl/status/statusor.h"
#include "tink/output_stream.h"
#include "tink/subtle/random.h"
#include "tink/util/ostream_output_stream.h"

namespace crypto {
namespace tink {
namespace {

std::unique_ptr<OutputStreamAdapter> GetOutputStreamAdapter(
    int buffer_size, std::stringbuf** buffer_ref) {
  auto string_stream = std::make_unique<std::stringstream>();
  // Reference to the stringstream buffer used for later validation.
  *buffer_ref = string_stream->rdbuf();
  auto output_stream = std::make_unique<util::OstreamOutputStream>(
      std::move(string_stream), buffer_size);
  return std::make_unique<OutputStreamAdapter>(std::move(output_stream));
}

TEST(OutputStreamAdapterTest, Basic) {
  std::stringbuf* buffer_ref;
  auto adapter = GetOutputStreamAdapter(-1, &buffer_ref);
  auto write_result = adapter->Write("something");
  ASSERT_TRUE(write_result.status().ok());
  EXPECT_EQ(write_result.value(), 9);
  EXPECT_TRUE(adapter->Close().ok());
  EXPECT_EQ(buffer_ref->str(), "something");
}

TEST(OutputStreamAdapterTest, MultipleWrite) {
  std::stringbuf* buffer_ref;
  auto adapter = GetOutputStreamAdapter(-1, &buffer_ref);
  auto write_result = adapter->Write("something");
  ASSERT_TRUE(write_result.status().ok());
  EXPECT_EQ(write_result.value(), 9);
  write_result = adapter->Write("123");
  ASSERT_TRUE(write_result.status().ok());
  EXPECT_EQ(write_result.value(), 3);
  write_result = adapter->Write("456");
  ASSERT_TRUE(write_result.status().ok());
  EXPECT_EQ(write_result.value(), 3);
  EXPECT_TRUE(adapter->Close().ok());
  EXPECT_EQ(buffer_ref->str(), "something123456");
}

TEST(OutputStreamAdapterTest, WriteAfterClose) {
  std::stringbuf* buffer_ref;
  auto adapter = GetOutputStreamAdapter(-1, &buffer_ref);
  ASSERT_TRUE(adapter->Close().ok());
  auto status = adapter->Write("something").status();
  EXPECT_EQ(status.code(), absl::StatusCode::kFailedPrecondition);
  EXPECT_THAT(std::string(status.message()),
              testing::HasSubstr("Stream closed"));
}

// In this test size of the OstreamOutputStream buffer is smaller than the
// size of data to be written, so multiple calls to Next() will be needed.
TEST(OutputStreamAdapterTest, MultipleNext) {
  std::stringbuf* buffer_ref;
  auto adapter = GetOutputStreamAdapter(10, &buffer_ref);
  std::string data = subtle::Random::GetRandomBytes(35);
  auto write_result = adapter->Write(data);
  ASSERT_TRUE(write_result.status().ok());
  EXPECT_EQ(write_result.value(), 35);
  EXPECT_TRUE(adapter->Close().ok());
  EXPECT_EQ(buffer_ref->str(), data);
}

class NegativeNextOutputStream : public OutputStream {
 public:
  absl::StatusOr<int> Next(void** data) override { return -1; }
  void BackUp(int count) override {}
  absl::Status Close() override { return absl::OkStatus(); }
  int64_t Position() const override { return 0; }
};

TEST(OutputStreamAdapterTest, NegativeNextReturnsInternalError) {
  OutputStreamAdapter adapter(std::make_unique<NegativeNextOutputStream>());

  absl::Status status = adapter.Write("something").status();

  EXPECT_EQ(status.code(), absl::StatusCode::kInternal);
  EXPECT_EQ(status.message(),
            "OutputStream::Next() returned negative byte count");
}

// Wraps an OutputStream and returns 0 available bytes on the first Next() call.
class ZeroFirstOutputStream : public OutputStream {
 public:
  explicit ZeroFirstOutputStream(std::unique_ptr<OutputStream> stream)
      : stream_(std::move(stream)) {}

  absl::StatusOr<int> Next(void** data) override {
    if (return_zero_next_) {
      return_zero_next_ = false;
      return 0;
    }
    return stream_->Next(data);
  }

  void BackUp(int count) override { stream_->BackUp(count); }
  absl::Status Close() override { return stream_->Close(); }
  int64_t Position() const override { return stream_->Position(); }

 private:
  std::unique_ptr<OutputStream> stream_;
  bool return_zero_next_ = true;
};

TEST(OutputStreamAdapterTest, ZeroNextIsSkipped) {
  auto string_stream = std::make_unique<std::stringstream>();
  std::stringbuf* buffer_ref = string_stream->rdbuf();
  auto stream = std::make_unique<ZeroFirstOutputStream>(
      std::make_unique<util::OstreamOutputStream>(std::move(string_stream)));
  OutputStreamAdapter adapter(std::move(stream));

  absl::StatusOr<int64_t> bytes_written = adapter.Write("something");

  ASSERT_TRUE(bytes_written.ok()) << bytes_written.status();
  EXPECT_EQ(*bytes_written, 9);
  EXPECT_TRUE(adapter.Close().ok());
  EXPECT_EQ(buffer_ref->str(), "something");
}

// OutputStream that discards written data into a reusable fixed-size buffer.
class DiscardingOutputStream : public OutputStream {
 public:
  explicit DiscardingOutputStream(int buffer_size)
      : buffer_(buffer_size, '\0') {}

  absl::StatusOr<int> Next(void** data) override {
    *data = buffer_.data();
    position_ += buffer_.size();
    return static_cast<int>(buffer_.size());
  }

  void BackUp(int count) override {
    position_ -= std::clamp(count, 0, static_cast<int>(buffer_.size()));
  }

  absl::Status Close() override { return absl::OkStatus(); }

  int64_t Position() const override { return position_; }

 private:
  std::string buffer_;
  int64_t position_ = 0;
};

TEST(OutputStreamAdapterTest, WriteMoreThanIntMaxBytes) {
  constexpr int64_t kDataSize =
      static_cast<int64_t>(std::numeric_limits<int>::max()) + 2;
  constexpr int kBufferSize = 1 << 20;  // 1 MiB
  auto stream = std::make_unique<DiscardingOutputStream>(kBufferSize);
  DiscardingOutputStream* stream_ptr = stream.get();
  OutputStreamAdapter adapter(std::move(stream));
  std::string data(kDataSize, 'a');

  absl::StatusOr<int64_t> bytes_written = adapter.Write(data);

  ASSERT_TRUE(bytes_written.ok()) << bytes_written.status();
  EXPECT_EQ(*bytes_written, kDataSize);
  EXPECT_TRUE(adapter.Close().ok());
  EXPECT_EQ(stream_ptr->Position(), kDataSize);
}

TEST(OutputStreamAdapterTest, NullStreamWriteReturnsFailedPrecondition) {
  OutputStreamAdapter adapter(nullptr);

  EXPECT_EQ(adapter.Write("something").status().code(),
            absl::StatusCode::kFailedPrecondition);
  EXPECT_EQ(adapter.Write("").status().code(),
            absl::StatusCode::kFailedPrecondition);
}

TEST(OutputStreamAdapterTest, NullStreamCloseReturnsFailedPrecondition) {
  OutputStreamAdapter adapter(nullptr);

  EXPECT_EQ(adapter.Close().code(), absl::StatusCode::kFailedPrecondition);
}

class NullBufferOutputStream : public OutputStream {
 public:
  absl::StatusOr<int> Next(void** data) override {
    *data = nullptr;
    return 10;
  }
  void BackUp(int /*count*/) override {}
  absl::Status Close() override { return absl::OkStatus(); }
  int64_t Position() const override { return 0; }
};

TEST(OutputStreamAdapterTest, NullBufferNextReturnsInternalError) {
  OutputStreamAdapter adapter(std::make_unique<NullBufferOutputStream>());

  absl::Status status = adapter.Write("something").status();

  EXPECT_EQ(status.code(), absl::StatusCode::kInternal);
  EXPECT_EQ(status.message(), "OutputStream::Next() returned null buffer");
}

// Returns a valid buffer on the first Next() call, then returns a positive byte
// count on the second Next() call without updating *data.
class UnsetSecondBufferOutputStream : public OutputStream {
 public:
  absl::StatusOr<int> Next(void** data) override {
    ++calls_;
    if (calls_ == 1) {
      *data = buffer_.data();
      return static_cast<int>(buffer_.size());
    }
    return static_cast<int>(buffer_.size());
  }
  void BackUp(int /*count*/) override {}
  absl::Status Close() override { return absl::OkStatus(); }
  int64_t Position() const override { return 0; }

 private:
  std::string buffer_ = std::string(4, '\0');
  int calls_ = 0;
};

TEST(OutputStreamAdapterTest, UnsetSubsequentBufferNextReturnsInternalError) {
  OutputStreamAdapter adapter(
      std::make_unique<UnsetSecondBufferOutputStream>());

  absl::Status status = adapter.Write("abcdefgh").status();

  EXPECT_EQ(status.code(), absl::StatusCode::kInternal);
  EXPECT_EQ(status.message(), "OutputStream::Next() returned null buffer");
}

}  // namespace
}  // namespace tink
}  // namespace crypto
