#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <algorithm>
#include <cctype>
#include <string>
#include <unordered_set>
#include <vector>

static int set_owned(PyObject* dictionary, const char* key, PyObject* value) {
    if (!value) {
        return -1;
    }

    const int result = PyDict_SetItemString(dictionary, key, value);
    Py_DECREF(value);
    return result;
}

static PyObject* analyze_text(PyObject*, PyObject* args) {
    PyObject* text = nullptr;

    if (!PyArg_ParseTuple(args, "U", &text)) {
        return nullptr;
    }

    const Py_ssize_t length = PyUnicode_GetLength(text);
    const int kind = PyUnicode_KIND(text);
    void* data = PyUnicode_DATA(text);

    Py_ssize_t alphanumeric_count = 0;
    Py_ssize_t digit_count = 0;
    Py_ssize_t symbol_count = 0;
    Py_ssize_t repeated_character_count = 0;
    Py_ssize_t maximum_token_length = 0;

    Py_UCS4 previous_character = 0;
    bool has_previous_character = false;

    std::vector<std::u32string> tokens;
    std::u32string current_token;

    for (Py_ssize_t index = 0; index < length; ++index) {
        const Py_UCS4 character = PyUnicode_READ(kind, data, index);
        const bool whitespace = Py_UNICODE_ISSPACE(character);
        const bool ascii_alphanumeric =
            character < 128 &&
            std::isalnum(static_cast<unsigned char>(character));
        const bool non_ascii = character >= 128;

        if (ascii_alphanumeric || non_ascii) {
            ++alphanumeric_count;
        }

        if (character < 128 && std::isdigit(static_cast<unsigned char>(character))) {
            ++digit_count;
        }

        if (!whitespace && !ascii_alphanumeric && !non_ascii) {
            ++symbol_count;
        }

        if (has_previous_character && character == previous_character) {
            ++repeated_character_count;
        }

        previous_character = character;
        has_previous_character = true;

        if (whitespace) {
            if (!current_token.empty()) {
                tokens.push_back(current_token);
                maximum_token_length = std::max(
                    maximum_token_length,
                    static_cast<Py_ssize_t>(current_token.size())
                );
                current_token.clear();
            }
        } else {
            current_token.push_back(static_cast<char32_t>(character));
        }
    }

    if (!current_token.empty()) {
        tokens.push_back(current_token);
        maximum_token_length = std::max(
            maximum_token_length,
            static_cast<Py_ssize_t>(current_token.size())
        );
    }

    const Py_ssize_t token_count = static_cast<Py_ssize_t>(tokens.size());

    std::unordered_set<std::u32string> unique_tokens(
        tokens.begin(),
        tokens.end()
    );

    const double safe_length = length > 0
        ? static_cast<double>(length)
        : 1.0;

    const double safe_token_count = token_count > 0
        ? static_cast<double>(token_count)
        : 1.0;

    const double unique_token_ratio = token_count > 0
        ? static_cast<double>(unique_tokens.size()) / safe_token_count
        : 1.0;

    const double repeated_token_ratio = token_count > 0
        ? static_cast<double>(token_count - unique_tokens.size()) / safe_token_count
        : 0.0;

    PyObject* result = PyDict_New();

    if (!result) {
        return nullptr;
    }

    if (
        set_owned(result, "text_length", PyLong_FromSsize_t(length)) < 0 ||
        set_owned(result, "token_count", PyLong_FromSsize_t(token_count)) < 0 ||
        set_owned(result, "max_token_length", PyLong_FromSsize_t(maximum_token_length)) < 0 ||
        set_owned(result, "unique_token_ratio", PyFloat_FromDouble(unique_token_ratio)) < 0 ||
        set_owned(result, "repeated_token_ratio", PyFloat_FromDouble(repeated_token_ratio)) < 0 ||
        set_owned(
            result,
            "repeated_character_ratio",
            PyFloat_FromDouble(static_cast<double>(repeated_character_count) / safe_length)
        ) < 0 ||
        set_owned(
            result,
            "alphanumeric_ratio",
            PyFloat_FromDouble(static_cast<double>(alphanumeric_count) / safe_length)
        ) < 0 ||
        set_owned(
            result,
            "digit_ratio",
            PyFloat_FromDouble(static_cast<double>(digit_count) / safe_length)
        ) < 0 ||
        set_owned(
            result,
            "symbol_ratio",
            PyFloat_FromDouble(static_cast<double>(symbol_count) / safe_length)
        ) < 0
    ) {
        Py_DECREF(result);
        return nullptr;
    }

    return result;
}

static PyMethodDef methods[] = {
    {"analyze_text", analyze_text, METH_VARARGS, nullptr},
    {nullptr, nullptr, 0, nullptr}
};

static PyModuleDef module = {
    PyModuleDef_HEAD_INIT,
    "_native_detector",
    nullptr,
    -1,
    methods
};

PyMODINIT_FUNC PyInit__native_detector() {
    return PyModule_Create(&module);
}