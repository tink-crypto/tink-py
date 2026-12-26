// Copyright 2026 Google LLC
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

#include "tink/cc/cc_key_manager.h"

#include <cstdint>
#include <memory>
#include <string>
#include <utility>

#include "gmock/gmock.h"
#include "gtest/gtest.h"
#include "absl/status/status.h"
#include "absl/status/statusor.h"
#include "absl/strings/string_view.h"
#include "tink/key_manager.h"
#include "tink/util/protobuf_helper.h"
#include "proto/tink.pb.h"
#include "tink/cc/pybind/tink_exception.h"

namespace crypto {
namespace tink {
namespace {

using ::google::crypto::tink::KeyData;
using ::google::crypto::tink::KeyTemplate;
using ::pybind11::google_tink::TinkException;
using ::testing::HasSubstr;

constexpr char kTestKeyType[] = "type.googleapis.com/test.DummyKey";
constexpr char kOtherKeyType[] = "type.googleapis.com/test.OtherKey";
constexpr char kTestPublicKeyType[] = "type.googleapis.com/test.DummyPublicKey";

struct DummyPrimitive {
  std::string key_value;
};

template <typename Fn>
void ExpectTinkException(Fn&& fn, absl::StatusCode expected_code,
                         absl::string_view expected_substr) {
  try {
    fn();
    FAIL() << "Expected TinkException with code "
           << static_cast<int>(expected_code);
  } catch (const TinkException& e) {
    EXPECT_EQ(e.error_code(), static_cast<int>(expected_code));
    EXPECT_THAT(e.what(), HasSubstr(expected_substr));
  }
}

class FakeKeyFactory : public virtual KeyFactory {
 public:
  absl::StatusOr<std::unique_ptr<portable_proto::MessageLite>> NewKey(
      const portable_proto::MessageLite& /*key_format*/) const override {
    return absl::UnimplementedError("not used");
  }

  absl::StatusOr<std::unique_ptr<portable_proto::MessageLite>> NewKey(
      absl::string_view /*serialized_key_format*/) const override {
    return absl::UnimplementedError("not used");
  }

  absl::StatusOr<std::unique_ptr<KeyData>> NewKeyData(
      absl::string_view serialized_key_format) const override {
    ++new_key_data_calls;
    if (!new_key_data_status.ok()) {
      return new_key_data_status;
    }
    if (return_null_key_data) {
      return std::unique_ptr<KeyData>(nullptr);
    }
    auto key_data = std::make_unique<KeyData>();
    key_data->set_type_url(kTestKeyType);
    key_data->set_value(std::string(serialized_key_format));
    key_data->set_key_material_type(KeyData::SYMMETRIC);
    return key_data;
  }

  mutable int new_key_data_calls = 0;
  absl::Status new_key_data_status = absl::OkStatus();
  bool return_null_key_data = false;
};

class FakePrivateKeyFactory : public FakeKeyFactory, public PrivateKeyFactory {
 public:
  absl::StatusOr<std::unique_ptr<KeyData>> GetPublicKeyData(
      absl::string_view serialized_private_key) const override {
    ++get_public_key_data_calls;
    if (!get_public_key_data_status.ok()) {
      return get_public_key_data_status;
    }
    if (return_null_public_key_data) {
      return std::unique_ptr<KeyData>(nullptr);
    }
    auto key_data = std::make_unique<KeyData>();
    key_data->set_type_url(kTestPublicKeyType);
    key_data->set_value(std::string(serialized_private_key));
    key_data->set_key_material_type(KeyData::ASYMMETRIC_PUBLIC);
    return key_data;
  }

  mutable int get_public_key_data_calls = 0;
  absl::Status get_public_key_data_status = absl::OkStatus();
  bool return_null_public_key_data = false;
};

// Intentionally omits type_url validation in GetPrimitive to verify that
// CcKeyManager enforces type_url matching itself.
class FakeKeyManager : public KeyManager<DummyPrimitive> {
 public:
  explicit FakeKeyManager(const KeyFactory* factory,
                          std::string key_type = kTestKeyType)
      : factory_(factory), key_type_(std::move(key_type)) {}

  absl::StatusOr<std::unique_ptr<DummyPrimitive>> GetPrimitive(
      const KeyData& key_data) const override {
    ++get_primitive_calls;
    if (!get_primitive_status.ok()) {
      return get_primitive_status;
    }
    if (return_null_primitive) {
      return std::unique_ptr<DummyPrimitive>(nullptr);
    }
    auto primitive = std::make_unique<DummyPrimitive>();
    primitive->key_value = key_data.value();
    return primitive;
  }

  absl::StatusOr<std::unique_ptr<DummyPrimitive>> GetPrimitive(
      const portable_proto::MessageLite& /*key*/) const override {
    return absl::UnimplementedError("not used");
  }

  uint32_t get_version() const override { return 0; }
  const std::string& get_key_type() const override { return key_type_; }
  const KeyFactory& get_key_factory() const override { return *factory_; }

  mutable int get_primitive_calls = 0;
  absl::Status get_primitive_status = absl::OkStatus();
  bool return_null_primitive = false;

 private:
  const KeyFactory* factory_;
  std::string key_type_;
};

std::string MakeSerializedKeyData(absl::string_view type_url,
                                  absl::string_view value) {
  KeyData key_data;
  key_data.set_type_url(std::string(type_url));
  key_data.set_value(std::string(value));
  return key_data.SerializeAsString();
}

std::string MakeSerializedKeyTemplate(absl::string_view type_url,
                                      absl::string_view value) {
  KeyTemplate key_template;
  key_template.set_type_url(std::string(type_url));
  key_template.set_value(std::string(value));
  return key_template.SerializeAsString();
}

TEST(CcKeyManagerTest, ConstructorRejectsNullKeyManager) {
  ExpectTinkException([] { CcKeyManager<DummyPrimitive> manager(nullptr); },
                      absl::StatusCode::kInvalidArgument,
                      "key_manager must be non-null");
}

TEST(CcKeyManagerTest, GetFromCcRegistryMissingKeyTypeThrows) {
  ExpectTinkException(
      [] {
        CcKeyManager<DummyPrimitive>::GetFromCcRegistry(
            "type.googleapis.com/test.MissingKey");
      },
      absl::StatusCode::kFailedPrecondition, "No manager for key type");
}

TEST(CcKeyManagerTest, KeyTypeReturnsUnderlyingType) {
  FakeKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  EXPECT_EQ(manager.KeyType(), kTestKeyType);
}

TEST(CcKeyManagerTest, GetPrimitiveSucceeds) {
  FakeKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  std::unique_ptr<DummyPrimitive> primitive =
      manager.GetPrimitive(MakeSerializedKeyData(kTestKeyType, "key-bytes"));

  ASSERT_NE(primitive, nullptr);
  EXPECT_EQ(primitive->key_value, "key-bytes");
  EXPECT_EQ(underlying.get_primitive_calls, 1);
}

TEST(CcKeyManagerTest, GetPrimitiveRejectsMalformedProtobuf) {
  FakeKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);
  std::string valid = MakeSerializedKeyData(kTestKeyType, "key-bytes");

  ExpectTinkException([&] { manager.GetPrimitive("\xff"); },
                      absl::StatusCode::kInvalidArgument,
                      "Could not parse serialized KeyData");
  ExpectTinkException([&] { manager.GetPrimitive(valid + "\xff"); },
                      absl::StatusCode::kInvalidArgument,
                      "Could not parse serialized KeyData");
  EXPECT_EQ(underlying.get_primitive_calls, 0);
}

TEST(CcKeyManagerTest, GetPrimitiveRejectsMismatchedTypeUrl) {
  FakeKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  ExpectTinkException(
      [&] {
        manager.GetPrimitive(MakeSerializedKeyData(kOtherKeyType, "key-bytes"));
      },
      absl::StatusCode::kInvalidArgument, "not supported");
  ExpectTinkException(
      [&] { manager.GetPrimitive(MakeSerializedKeyData("", "key-bytes")); },
      absl::StatusCode::kInvalidArgument, "not supported");
  EXPECT_EQ(underlying.get_primitive_calls, 0);
}

TEST(CcKeyManagerTest, GetPrimitiveRejectsNullPrimitiveResult) {
  FakeKeyFactory factory;
  FakeKeyManager underlying(&factory);
  underlying.return_null_primitive = true;
  CcKeyManager<DummyPrimitive> manager(&underlying);

  ExpectTinkException(
      [&] {
        manager.GetPrimitive(MakeSerializedKeyData(kTestKeyType, "key-bytes"));
      },
      absl::StatusCode::kInternal, "null primitive");
}

TEST(CcKeyManagerTest, GetPrimitivePropagatesUnderlyingError) {
  FakeKeyFactory factory;
  FakeKeyManager underlying(&factory);
  underlying.get_primitive_status = absl::PermissionDeniedError("denied");
  CcKeyManager<DummyPrimitive> manager(&underlying);

  ExpectTinkException(
      [&] {
        manager.GetPrimitive(MakeSerializedKeyData(kTestKeyType, "key-bytes"));
      },
      absl::StatusCode::kPermissionDenied, "denied");
}

TEST(CcKeyManagerTest, NewKeyDataSucceeds) {
  FakeKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  std::string serialized = manager.NewKeyData(
      MakeSerializedKeyTemplate(kTestKeyType, "format-bytes"));

  KeyData parsed;
  ASSERT_TRUE(parsed.ParseFromString(serialized));
  EXPECT_EQ(parsed.type_url(), kTestKeyType);
  EXPECT_EQ(parsed.value(), "format-bytes");
  EXPECT_EQ(factory.new_key_data_calls, 1);
}

TEST(CcKeyManagerTest, NewKeyDataRejectsMalformedProtobuf) {
  FakeKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);
  std::string valid = MakeSerializedKeyTemplate(kTestKeyType, "format-bytes");

  ExpectTinkException([&] { manager.NewKeyData("\xff"); },
                      absl::StatusCode::kInvalidArgument,
                      "Could not parse serialized KeyTemplate");
  ExpectTinkException([&] { manager.NewKeyData(valid + "\xff"); },
                      absl::StatusCode::kInvalidArgument,
                      "Could not parse serialized KeyTemplate");
  EXPECT_EQ(factory.new_key_data_calls, 0);
}

TEST(CcKeyManagerTest, NewKeyDataRejectsMismatchedTypeUrl) {
  FakeKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  ExpectTinkException(
      [&] {
        manager.NewKeyData(
            MakeSerializedKeyTemplate(kOtherKeyType, "format-bytes"));
      },
      absl::StatusCode::kInvalidArgument, "not supported");
  EXPECT_EQ(factory.new_key_data_calls, 0);
}

TEST(CcKeyManagerTest, NewKeyDataRejectsNullKeyDataResult) {
  FakeKeyFactory factory;
  factory.return_null_key_data = true;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  ExpectTinkException(
      [&] {
        manager.NewKeyData(
            MakeSerializedKeyTemplate(kTestKeyType, "format-bytes"));
      },
      absl::StatusCode::kInternal, "null KeyData");
}

TEST(CcKeyManagerTest, NewKeyDataPropagatesFactoryError) {
  FakeKeyFactory factory;
  factory.new_key_data_status = absl::UnimplementedError("no new keys");
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  ExpectTinkException(
      [&] {
        manager.NewKeyData(
            MakeSerializedKeyTemplate(kTestKeyType, "format-bytes"));
      },
      absl::StatusCode::kUnimplemented, "no new keys");
}

TEST(CcKeyManagerTest, GetPublicKeyDataSucceeds) {
  FakePrivateKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  std::string serialized = manager.GetPublicKeyData(
      MakeSerializedKeyData(kTestKeyType, "private-key-bytes"));

  KeyData parsed;
  ASSERT_TRUE(parsed.ParseFromString(serialized));
  EXPECT_EQ(parsed.type_url(), kTestPublicKeyType);
  EXPECT_EQ(parsed.value(), "private-key-bytes");
  EXPECT_EQ(factory.get_public_key_data_calls, 1);
}

TEST(CcKeyManagerTest, GetPublicKeyDataRejectsNonPrivateKeyManager) {
  FakeKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  ExpectTinkException(
      [&] {
        manager.GetPublicKeyData(
            MakeSerializedKeyData(kTestKeyType, "private-key-bytes"));
      },
      absl::StatusCode::kInvalidArgument, "does not have a PrivateKeyFactory");
}

TEST(CcKeyManagerTest, GetPublicKeyDataRejectsMalformedProtobuf) {
  FakePrivateKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);
  std::string valid = MakeSerializedKeyData(kTestKeyType, "private-key-bytes");

  ExpectTinkException([&] { manager.GetPublicKeyData("\xff"); },
                      absl::StatusCode::kInvalidArgument,
                      "Could not parse serialized KeyData");
  ExpectTinkException([&] { manager.GetPublicKeyData(valid + "\xff"); },
                      absl::StatusCode::kInvalidArgument,
                      "Could not parse serialized KeyData");
  EXPECT_EQ(factory.get_public_key_data_calls, 0);
}

TEST(CcKeyManagerTest, GetPublicKeyDataRejectsMismatchedTypeUrl) {
  FakePrivateKeyFactory factory;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  ExpectTinkException(
      [&] {
        manager.GetPublicKeyData(
            MakeSerializedKeyData(kOtherKeyType, "private-key-bytes"));
      },
      absl::StatusCode::kInvalidArgument, "not supported");
  ExpectTinkException(
      [&] {
        manager.GetPublicKeyData(
            MakeSerializedKeyData("", "private-key-bytes"));
      },
      absl::StatusCode::kInvalidArgument, "not supported");
  EXPECT_EQ(factory.get_public_key_data_calls, 0);
}

TEST(CcKeyManagerTest, GetPublicKeyDataRejectsNullKeyDataResult) {
  FakePrivateKeyFactory factory;
  factory.return_null_public_key_data = true;
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  ExpectTinkException(
      [&] {
        manager.GetPublicKeyData(
            MakeSerializedKeyData(kTestKeyType, "private-key-bytes"));
      },
      absl::StatusCode::kInternal, "null KeyData");
}

TEST(CcKeyManagerTest, GetPublicKeyDataPropagatesFactoryError) {
  FakePrivateKeyFactory factory;
  factory.get_public_key_data_status = absl::InvalidArgumentError("bad key");
  FakeKeyManager underlying(&factory);
  CcKeyManager<DummyPrimitive> manager(&underlying);

  ExpectTinkException(
      [&] {
        manager.GetPublicKeyData(
            MakeSerializedKeyData(kTestKeyType, "private-key-bytes"));
      },
      absl::StatusCode::kInvalidArgument, "bad key");
}

}  // namespace
}  // namespace tink
}  // namespace crypto
