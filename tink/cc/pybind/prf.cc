// Copyright 2019 Google LLC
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

#include "tink/cc/pybind/prf.h"

#include <cstddef>
#include <limits>
#include <string>

#include "absl/status/status.h"
#include "absl/status/statusor.h"
#include "absl/strings/str_cat.h"
#include "absl/strings/string_view.h"
#include "pybind11/pybind11.h"
#include "tink/cc/pybind/tink_exception.h"
#include "tink/prf/prf_set.h"

namespace crypto {
namespace tink {

using pybind11::google_tink::TinkException;

namespace {

// Upper bound for requested PRF output lengths in Python bindings.
// Clamping to min(INT_MAX, PY_SSIZE_T_MAX) prevents silent 64-bit-to-32-bit
// signed truncation in underlying C++ streaming PRF readers (which take `int`
// byte counts) and ensures the resulting `bytes` length always fits in
// `Py_ssize_t`.
constexpr size_t kIntMax =
    static_cast<size_t>(std::numeric_limits<int>::max());
constexpr size_t kSsizeMax =
    static_cast<size_t>(std::numeric_limits<pybind11::ssize_t>::max());
constexpr size_t kMaxPrfOutputLength =
    kIntMax < kSsizeMax ? kIntMax : kSsizeMax;

size_t ParsePrfOutputLength(pybind11::handle output_length_obj) {
  PyObject* ptr = output_length_obj.ptr();
  if (ptr == nullptr || PyBool_Check(ptr) || !PyLong_Check(ptr)) {
    throw pybind11::type_error("output_length must be an int");
  }
  int overflow = 0;
  const long long raw_value = PyLong_AsLongLongAndOverflow(ptr, &overflow);
  if (raw_value == -1 && PyErr_Occurred() != nullptr) {
    throw pybind11::error_already_set();
  }
  if (overflow < 0 || (overflow == 0 && raw_value < 0)) {
    throw TinkException(
        absl::InvalidArgumentError("output_length must be non-negative"));
  }
  if (overflow > 0 ||
      static_cast<unsigned long long>(raw_value) >
          static_cast<unsigned long long>(kMaxPrfOutputLength)) {
    throw TinkException(absl::InvalidArgumentError(
        absl::StrCat("output_length exceeds maximum supported size of ",
                     kMaxPrfOutputLength, " bytes")));
  }
  return static_cast<size_t>(raw_value);
}

pybind11::bytes ComputePrf(const Prf& self, const pybind11::bytes& input_data,
                           pybind11::handle output_length_obj) {
  const size_t output_length = ParsePrfOutputLength(output_length_obj);

  char* input_buf = nullptr;
  pybind11::ssize_t input_len = 0;
  if (PyBytes_AsStringAndSize(input_data.ptr(), &input_buf, &input_len) != 0) {
    throw pybind11::error_already_set();
  }
  if (input_len < 0) {
    throw TinkException(absl::InternalError("Invalid bytes length"));
  }
  const absl::string_view input_view(input_buf != nullptr ? input_buf : "",
                                     static_cast<size_t>(input_len));

  absl::StatusOr<std::string> result = self.Compute(input_view, output_length);
  if (!result.ok()) {
    throw TinkException(result.status());
  }
  if (result->size() != output_length) {
    throw TinkException(absl::InternalError(
        absl::StrCat("PRF returned ", result->size(), " bytes, expected ",
                     output_length)));
  }
  PyObject* raw_bytes = PyBytes_FromStringAndSize(
      result->data(), static_cast<pybind11::ssize_t>(result->size()));
  if (raw_bytes == nullptr) {
    throw pybind11::error_already_set();
  }
  return pybind11::reinterpret_steal<pybind11::bytes>(raw_bytes);
}

}  // namespace

void PybindRegisterPrf(pybind11::module* module) {
  namespace py = pybind11;
  py::module& m = *module;

  py::class_<Prf>(m, "Prf", "The interface for PRF.")
      // We only wrap PrfSet objects that contain a single PRF. Therefore, we
      // only need the function "compute_primary".
      .def("compute", &ComputePrf, py::arg("input_data"),
           py::arg("output_length"),
           "Computes the value of the primary (and only) PRF.");
}

}  // namespace tink
}  // namespace crypto
