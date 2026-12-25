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

#include "tink/cc/python_output_stream.h"

#include <algorithm>
#include <cstddef>
#include <cstring>
#include <memory>
#include <string>
#include <utility>

#include "gtest/gtest.h"
#include "absl/memory/memory.h"
#include "absl/status/status.h"
#include "absl/status/statusor.h"
#include "absl/strings/str_cat.h"
#include "absl/strings/string_view.h"
#include "tink/subtle/random.h"
#include "tink/cc/python_file_object_adapter.h"
#include "tink/cc/test_util.h"

namespace crypto {
namespace tink {
namespace {

// Writes 'contents' to the specified 'output_stream', and closes the stream.
// Returns the status of output_stream->Close()-operation, or a non-OK status
// of a prior output_stream->Next()-operation, if any.
absl::Status WriteToStream(PythonOutputStream* output_stream,
                           absl::string_view contents) {
  void* buffer;
  int pos = 0;
  int remaining = contents.length();
  int available_space = 0;
  int available_bytes = 0;
  while (remaining > 0) {
    auto next_result = output_stream->Next(&buffer);
    if (!next_result.ok()) return next_result.status();
    available_space = next_result.value();
    available_bytes = std::min(available_space, remaining);
    memcpy(buffer, contents.data() + pos, available_bytes);
    remaining -= available_bytes;
    pos += available_bytes;
  }
  if (available_space > available_bytes) {
    output_stream->BackUp(available_space - available_bytes);
  }
  return output_stream->Close();
}

TEST(PythonOutputStreamTest, WritingStreams) {
  for (size_t stream_size : {0, 10, 100, 1000, 10000, 100000, 1000000}) {
    SCOPED_TRACE(absl::StrCat("stream_size = ", stream_size));
    std::string stream_contents = subtle::Random::GetRandomBytes(stream_size);
    auto output = std::make_unique<test::TestWritableObject>();
    std::string* output_buffer = output->GetBuffer();
    auto output_stream =
        std::make_unique<PythonOutputStream>(std::move(output));
    auto status = WriteToStream(output_stream.get(), stream_contents);
    EXPECT_TRUE(status.ok()) << status;
    EXPECT_EQ(stream_size, output_buffer->size());
    EXPECT_EQ(stream_contents, *output_buffer);
  }
}

TEST(PythonOutputStreamTest, CustomBufferSizes) {
  int stream_size = 1024 * 1024;
  std::string stream_contents = subtle::Random::GetRandomBytes(stream_size);
  for (int buffer_size : {1, 10, 100, 1000, 10000, 100000, 1000000}) {
    SCOPED_TRACE(absl::StrCat("buffer_size = ", buffer_size));
    auto output = std::make_unique<test::TestWritableObject>();
    std::string* output_buffer = output->GetBuffer();
    auto output_stream =
        std::make_unique<PythonOutputStream>(std::move(output), buffer_size);
    void* buffer;
    auto next_result = output_stream->Next(&buffer);
    EXPECT_TRUE(next_result.ok()) << next_result.status();
    EXPECT_EQ(buffer_size, next_result.value());
    output_stream->BackUp(buffer_size);
    auto status = WriteToStream(output_stream.get(), stream_contents);
    EXPECT_TRUE(status.ok()) << status;
    EXPECT_EQ(stream_size, output_buffer->size());
    EXPECT_EQ(stream_contents, *output_buffer);
  }
}

TEST(PythonOutputStreamTest, BackupAndPosition) {
  int stream_size = 1024 * 1024;
  int buffer_size = 1234;
  void* buffer;
  std::string stream_contents = subtle::Random::GetRandomBytes(stream_size);
  auto output = std::make_unique<test::TestWritableObject>();
  std::string* output_buffer = output->GetBuffer();

  // Prepare the stream and do the first call to Next().
  auto output_stream =
      std::make_unique<PythonOutputStream>(std::move(output), buffer_size);
  EXPECT_EQ(0, output_stream->Position());
  auto next_result = output_stream->Next(&buffer);
  EXPECT_TRUE(next_result.ok()) << next_result.status();
  EXPECT_EQ(buffer_size, next_result.value());
  EXPECT_EQ(buffer_size, output_stream->Position());
  std::memcpy(buffer, stream_contents.data(), buffer_size);

  // BackUp several times, but in total fewer bytes than returned by Next().
  int total_backup_size = 0;
  for (int backup_size : {0, 1, 5, 0, 10, 100, -42, 400, 20, -100}) {
    SCOPED_TRACE(absl::StrCat("backup_size = ", backup_size));
    output_stream->BackUp(backup_size);
    total_backup_size += std::max(backup_size, 0);
    EXPECT_EQ(buffer_size - total_backup_size, output_stream->Position());
  }
  EXPECT_LT(total_backup_size, next_result.value());

  // Call Next(), it should succeed.
  next_result = output_stream->Next(&buffer);
  EXPECT_TRUE(next_result.ok()) << next_result.status();

  // BackUp() some bytes, again fewer than returned by Next().
  total_backup_size = 0;
  for (int backup_size : {0, 72, -94, 37, 82}) {
    SCOPED_TRACE(absl::StrCat("backup_size = ", backup_size));
    output_stream->BackUp(backup_size);
    total_backup_size += std::max(0, backup_size);
    EXPECT_EQ(buffer_size - total_backup_size, output_stream->Position());
  }
  EXPECT_LT(total_backup_size, next_result.value());

  // Call Next(), it should succeed;
  next_result = output_stream->Next(&buffer);
  EXPECT_TRUE(next_result.ok()) << next_result.status();

  // Call Next() again, it should return a full block.
  auto prev_position = output_stream->Position();
  next_result = output_stream->Next(&buffer);
  EXPECT_TRUE(next_result.ok()) << next_result.status();
  EXPECT_EQ(buffer_size, next_result.value());
  EXPECT_EQ(prev_position + buffer_size, output_stream->Position());
  std::memcpy(buffer, stream_contents.data() + buffer_size, buffer_size);

  // BackUp a few times, with total over the returned buffer_size.
  total_backup_size = 0;
  for (int backup_size :
           {0, 72, -100, buffer_size / 2, 200, -25, buffer_size / 2, 42}) {
    SCOPED_TRACE(absl::StrCat("backup_size = ", backup_size));
    output_stream->BackUp(backup_size);
    total_backup_size = std::min(buffer_size,
                                 total_backup_size + std::max(backup_size, 0));
    EXPECT_EQ(prev_position + buffer_size - total_backup_size,
              output_stream->Position());
  }
  EXPECT_EQ(total_backup_size, buffer_size);
  EXPECT_EQ(prev_position, output_stream->Position());

  // Call Next() again, it should return a full block.
  next_result = output_stream->Next(&buffer);
  EXPECT_TRUE(next_result.ok()) << next_result.status();
  EXPECT_EQ(buffer_size, next_result.value());
  EXPECT_EQ(prev_position + buffer_size, output_stream->Position());
  std::memcpy(buffer, stream_contents.data() + buffer_size, buffer_size);

  // Write the remaining stream contents to stream.
  auto status = WriteToStream(
      output_stream.get(), stream_contents.substr(output_stream->Position()));
  EXPECT_TRUE(status.ok()) << status;
  EXPECT_EQ(stream_size, output_buffer->size());
  EXPECT_EQ(stream_contents, *output_buffer);
}

class CustomWriteAdapter : public PythonFileObjectAdapter {
 public:
  explicit CustomWriteAdapter(absl::StatusOr<int> write_result)
      : write_result_(std::move(write_result)) {}

  absl::StatusOr<int> Write(absl::string_view data) override {
    ++write_calls_;
    if (return_oversized_) {
      return static_cast<int>(data.size()) + 1;
    }
    return write_result_;
  }

  absl::Status Close() override { return absl::OkStatus(); }

  absl::StatusOr<std::string> Read(int size) override {
    return absl::Status(absl::StatusCode::kUnimplemented, "not readable");
  }

  void SetReturnOversized(bool oversized) { return_oversized_ = oversized; }
  int write_calls() const { return write_calls_; }

 private:
  absl::StatusOr<int> write_result_;
  bool return_oversized_ = false;
  int write_calls_ = 0;
};

TEST(PythonOutputStreamTest, CloseFailsOnNegativeWrite) {
  auto adapter = std::make_shared<CustomWriteAdapter>(-1);
  PythonOutputStream stream(adapter, /*buffer_size=*/16);
  void* buffer;
  auto next_result = stream.Next(&buffer);
  ASSERT_TRUE(next_result.ok()) << next_result.status();
  std::memset(buffer, 'a', next_result.value());

  absl::Status status = stream.Close();
  EXPECT_EQ(status.code(), absl::StatusCode::kInternal);
  EXPECT_EQ(adapter->write_calls(), 1);
  EXPECT_EQ(stream.Close().code(), absl::StatusCode::kInternal);
  EXPECT_EQ(adapter->write_calls(), 1);
}

TEST(PythonOutputStreamTest, CloseFailsOnOversizedWrite) {
  auto adapter = std::make_shared<CustomWriteAdapter>(0);
  adapter->SetReturnOversized(true);
  PythonOutputStream stream(adapter, /*buffer_size=*/16);
  void* buffer;
  auto next_result = stream.Next(&buffer);
  ASSERT_TRUE(next_result.ok()) << next_result.status();
  std::memset(buffer, 'b', next_result.value());

  absl::Status status = stream.Close();
  EXPECT_EQ(status.code(), absl::StatusCode::kInternal);
  EXPECT_EQ(adapter->write_calls(), 1);
  EXPECT_EQ(stream.Close().code(), absl::StatusCode::kInternal);
  EXPECT_EQ(adapter->write_calls(), 1);
}

TEST(PythonOutputStreamTest, ClosePersistsWriteError) {
  auto adapter = std::make_shared<CustomWriteAdapter>(
      absl::Status(absl::StatusCode::kUnknown, "disk full"));
  PythonOutputStream stream(adapter, /*buffer_size=*/16);
  void* buffer;
  auto next_result = stream.Next(&buffer);
  ASSERT_TRUE(next_result.ok()) << next_result.status();
  std::memset(buffer, 'c', next_result.value());

  absl::Status status = stream.Close();
  EXPECT_EQ(status.code(), absl::StatusCode::kUnknown);
  EXPECT_EQ(adapter->write_calls(), 1);
  EXPECT_EQ(stream.Close().code(), absl::StatusCode::kUnknown);
  EXPECT_EQ(adapter->write_calls(), 1);
}

TEST(PythonOutputStreamTest, NextFailsOnNegativeWrite) {
  auto adapter = std::make_shared<CustomWriteAdapter>(-1);
  PythonOutputStream stream(adapter, /*buffer_size=*/16);
  void* buffer;
  ASSERT_TRUE(stream.Next(&buffer).ok());
  std::memset(buffer, 'd', 16);

  auto next_result = stream.Next(&buffer);
  EXPECT_EQ(next_result.status().code(), absl::StatusCode::kInternal);
}

}  // namespace
}  // namespace tink
}  // namespace crypto
