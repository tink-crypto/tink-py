// Copyright 2019 Google Inc.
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

#include "tink/cc/pybind/cc_key_manager.h"

#include <memory>
#include <string>

#include "absl/memory/memory.h"
#include "pybind11/pybind11.h"
#include "tink/aead.h"
#include "tink/deterministic_aead.h"
#include "tink/hybrid_decrypt.h"
#include "tink/hybrid_encrypt.h"
#include "tink/mac.h"
#include "tink/prf/prf_set.h"
#include "tink/public_key_sign.h"
#include "tink/public_key_verify.h"
#include "tink/streaming_aead.h"
#include "tink/cc/cc_key_manager.h"

namespace crypto {
namespace tink {

namespace py_thin_wrappers {

template <typename PrimitiveType>
std::unique_ptr<pybind11::class_<CcKeyManager<PrimitiveType>>> WrapCcKeyManager(
    pybind11::module& m, const char* py_class_name,
    const char* py_class_docstring) {
  namespace py = pybind11;
  auto cls = absl::make_unique<py::class_<CcKeyManager<PrimitiveType>>>(
      m, py_class_name, py_class_docstring);
  cls->def_static("from_cc_registry",
                  &CcKeyManager<PrimitiveType>::GetFromCcRegistry,
                  py::arg("type_url").none(false));
  cls->def(
      "primitive",
      [](const CcKeyManager<PrimitiveType>& self,
         const std::string& serialized_key_data) {
        return self.GetPrimitive(serialized_key_data);
      },
      py::arg("serialized_key_data").none(false));
  cls->def("key_type", [](const CcKeyManager<PrimitiveType>& self) {
    return self.KeyType();
  });
  cls->def(
      "new_key_data",
      [](const CcKeyManager<PrimitiveType>& self,
         const std::string& serialized_key_template) -> py::bytes {
        return py::bytes(self.NewKeyData(serialized_key_template));
      },
      py::arg("serialized_key_template").none(false));
  return cls;
}

template <typename PrimitiveType>
std::unique_ptr<pybind11::class_<CcKeyManager<PrimitiveType>>>
WrapCcPrivateKeyManager(pybind11::module& m, const char* py_class_name,
                        const char* py_class_docstring) {
  namespace py = pybind11;
  auto cls =
      WrapCcKeyManager<PrimitiveType>(m, py_class_name, py_class_docstring);
  cls->def(
      "public_key_data",
      [](const CcKeyManager<PrimitiveType>& self,
         const std::string& key_data) -> py::bytes {
        return py::bytes(self.GetPublicKeyData(key_data));
      },
      py::arg("key_data").none(false));
  return cls;
}

}  // namespace py_thin_wrappers

void PybindRegisterCcKeyManager(pybind11::module* module) {
  namespace py = pybind11;
  py::module& m = *module;

  py_thin_wrappers::WrapCcKeyManager<Aead>(
      m, "AeadKeyManager",
      "Key Manager for AEAD (authenticated encryption with associated data).");
  py_thin_wrappers::WrapCcKeyManager<DeterministicAead>(
      m, "DeterministicAeadKeyManager", "Key Manager for Deterministic AEAD.");
  py_thin_wrappers::WrapCcKeyManager<StreamingAead>(
      m, "StreamingAeadKeyManager", "Key Manager for Streaming AEAD.");
  py_thin_wrappers::WrapCcPrivateKeyManager<HybridDecrypt>(
      m, "HybridDecryptKeyManager", "Key Manager for HybridDecrypt.");
  py_thin_wrappers::WrapCcKeyManager<HybridEncrypt>(
      m, "HybridEncryptKeyManager", "Key Manager for HybridEncrypt.");
  py_thin_wrappers::WrapCcKeyManager<Mac>(
      m, "MacKeyManager", "Key Manager for MAC (message authentication code).");
  py_thin_wrappers::WrapCcKeyManager<Prf>(m, "PrfKeyManager",
                                          "Key Manager for Prf.");
  py_thin_wrappers::WrapCcPrivateKeyManager<PublicKeySign>(
      m, "PublicKeySignKeyManager", "Key Manager for Public Key signing.");
  py_thin_wrappers::WrapCcKeyManager<PublicKeyVerify>(
      m, "PublicKeyVerifyKeyManager",
      "Key Manager for Public Key verification.");
}

}  // namespace tink
}  // namespace crypto
