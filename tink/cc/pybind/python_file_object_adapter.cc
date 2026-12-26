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

#include "tink/cc/pybind/python_file_object_adapter.h"

#include <cstddef>
#include <cstdint>
#include <exception>
#include <limits>
#include <memory>
#include <string>

#include "absl/status/status.h"
#include "absl/status/statusor.h"
#include "absl/strings/string_view.h"
#include "pybind11/pybind11.h"
#include "tink/cc/python_file_object_adapter.h"

namespace crypto {
namespace tink {

namespace {

// Maximum byte count that can be safely converted to pybind11::bytes and
// returned as a signed int by PythonFileObjectAdapter::Write.
constexpr size_t kMaxWriteSize =
    static_cast<size_t>(std::numeric_limits<int>::max()) <
            static_cast<size_t>(std::numeric_limits<pybind11::ssize_t>::max())
        ? static_cast<size_t>(std::numeric_limits<int>::max())
        : static_cast<size_t>(std::numeric_limits<pybind11::ssize_t>::max());

[[noreturn]] void RaisePureVirtualMethodError(const char* method_name) {
  std::string message =
      std::string("PythonFileObjectAdapter.") + method_name +
      "() is purely virtual and must be overridden in a subclass.";
  PyErr_SetString(PyExc_NotImplementedError, message.c_str());
  throw pybind11::error_already_set();
}

}  // namespace

class Pybind11PythonFileObjectAdapter : public PythonFileObjectAdapter {
 public:
  // Inherit the constructors.
  using PythonFileObjectAdapter::PythonFileObjectAdapter;

  // Trampoline for each virtual member function.
  //
  // The implementations are modeled after PYBIND11_OVERLOAD_INT defined in
  // pybind11/pybind11.h, and convert all exceptions to a non-OK absl::Status
  // so that C++ exceptions never unwind through code compiled with
  // -fno-exceptions (or similar, depending on the platform).

  absl::StatusOr<int> Write(absl::string_view data) override {
    if (data.size() > kMaxWriteSize) {
      return absl::Status(absl::StatusCode::kInvalidArgument,
                          "Data size exceeds maximum supported write size.");
    }
    if (!Py_IsInitialized()) {
      return absl::Status(absl::StatusCode::kFailedPrecondition,
                          "Python interpreter is not initialized.");
    }
    pybind11::gil_scoped_acquire gil;
    try {
      pybind11::function overload = pybind11::get_overload(
          static_cast<const PythonFileObjectAdapter*>(this), "write");
      if (!overload) {
        return absl::Status(absl::StatusCode::kUnimplemented,
                            "No Python overload is defined for write.");
      }
      pybind11::bytes py_data(data.empty() ? "" : data.data(), data.size());
      pybind11::object o = overload(py_data);
      if (PyBool_Check(o.ptr()) || !PyLong_Check(o.ptr())) {
        return absl::Status(absl::StatusCode::kInvalidArgument,
                            "Python write() returned a non-integer value.");
      }
      int overflow = 0;
      long long written = PyLong_AsLongLongAndOverflow(o.ptr(), &overflow);
      if (written == -1 && PyErr_Occurred()) {
        PyErr_Clear();
        return absl::Status(
            absl::StatusCode::kInvalidArgument,
            "Failed to convert Python write() return value to integer.");
      }
      if (overflow != 0 || written < 0 ||
          static_cast<uint64_t>(written) > data.size() ||
          written > std::numeric_limits<int>::max()) {
        return absl::Status(
            absl::StatusCode::kInvalidArgument,
            "Python write() returned an out-of-range byte count.");
      }
      return static_cast<int>(written);
    } catch (const std::exception& e) {
      std::string message = e.what();
      if (PyErr_Occurred()) {
        PyErr_Clear();
      }
      return absl::Status(absl::StatusCode::kUnknown, message);
    } catch (...) {
      if (PyErr_Occurred()) {
        PyErr_Clear();
      }
      return absl::Status(
          absl::StatusCode::kUnknown,
          "Unknown exception in PythonFileObjectAdapter::Write.");
    }
  }

  absl::Status Close() override {
    if (!Py_IsInitialized()) {
      return absl::Status(absl::StatusCode::kFailedPrecondition,
                          "Python interpreter is not initialized.");
    }
    pybind11::gil_scoped_acquire gil;
    try {
      pybind11::function overload = pybind11::get_overload(
          static_cast<const PythonFileObjectAdapter*>(this), "close");
      if (!overload) {
        return absl::Status(absl::StatusCode::kUnimplemented,
                            "No Python overload is defined for close.");
      }
      overload(); /* Ignoring return value. */
      return absl::Status();
    } catch (const std::exception& e) {
      std::string message = e.what();
      if (PyErr_Occurred()) {
        PyErr_Clear();
      }
      return absl::Status(absl::StatusCode::kUnknown, message);
    } catch (...) {
      if (PyErr_Occurred()) {
        PyErr_Clear();
      }
      return absl::Status(
          absl::StatusCode::kUnknown,
          "Unknown exception in PythonFileObjectAdapter::Close.");
    }
  }

  absl::StatusOr<std::string> Read(int size) override {
    if (size < 0) {
      return absl::Status(absl::StatusCode::kInvalidArgument,
                          "Read size must be non-negative.");
    }
    if (!Py_IsInitialized()) {
      return absl::Status(absl::StatusCode::kFailedPrecondition,
                          "Python interpreter is not initialized.");
    }
    pybind11::gil_scoped_acquire gil;
    try {
      pybind11::function overload = pybind11::get_overload(
          static_cast<const PythonFileObjectAdapter*>(this), "read");
      if (!overload) {
        return absl::Status(absl::StatusCode::kUnimplemented,
                            "No Python overload is defined for read.");
      }
      pybind11::object o = overload(size);
      if (!PyBytes_Check(o.ptr())) {
        return absl::Status(absl::StatusCode::kInvalidArgument,
                            "Python read() must return bytes.");
      }
      char* buffer = nullptr;
      pybind11::ssize_t length = 0;
      if (PyBytes_AsStringAndSize(o.ptr(), &buffer, &length) != 0) {
        PyErr_Clear();
        return absl::Status(absl::StatusCode::kInternal,
                            "Failed to extract bytes from Python read().");
      }
      if (length < 0 ||
          static_cast<size_t>(length) > static_cast<size_t>(size)) {
        return absl::Status(
            absl::StatusCode::kInvalidArgument,
            "Python read() returned more bytes than requested.");
      }
      if (length == 0) {
        return std::string();
      }
      if (buffer == nullptr) {
        return absl::Status(absl::StatusCode::kInternal,
                            "Failed to extract bytes from Python read().");
      }
      return std::string(buffer, static_cast<size_t>(length));
    } catch (const std::exception& e) {
      std::string message = e.what();
      if (PyErr_Occurred()) {
        PyErr_Clear();
      }
      return absl::Status(absl::StatusCode::kUnknown, message);
    } catch (...) {
      if (PyErr_Occurred()) {
        PyErr_Clear();
      }
      return absl::Status(
          absl::StatusCode::kUnknown,
          "Unknown exception in PythonFileObjectAdapter::Read.");
    }
  }
};

void PybindRegisterPythonFileObjectAdapter(pybind11::module* module) {
  namespace py = pybind11;
  py::module& m = *module;

  py::class_<PythonFileObjectAdapter, Pybind11PythonFileObjectAdapter,
             std::shared_ptr<PythonFileObjectAdapter>>(
      m, "PythonFileObjectAdapter")
      .def(py::init<>())
      .def(
          "write",
          [](PythonFileObjectAdapter&, const py::bytes&) -> int {
            // Purely virtual methods must be overridden in a Python subclass.
            // Raise NotImplementedError rather than aborting the interpreter.
            RaisePureVirtualMethodError("write");
          },
          py::arg("data"))
      .def("close",
           [](PythonFileObjectAdapter&) -> void {
             RaisePureVirtualMethodError("close");
           })
      .def(
          "read",
          [](PythonFileObjectAdapter&, int) -> py::bytes {
            RaisePureVirtualMethodError("read");
          },
          py::arg("size"));
}

}  // namespace tink
}  // namespace crypto
