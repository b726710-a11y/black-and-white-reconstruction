// Static GDExtension facade. The v1 kernel never sees an engine object.
#include "gdextension_interface.h"
#include "sdk.h"
#include "live.hpp"
#include <memory>
#include <string>

namespace {
constexpr auto STRING = GDEXTENSION_VARIANT_TYPE_STRING;
constexpr auto NAME = GDEXTENSION_VARIANT_TYPE_STRING_NAME;
// Verified against the dumped x86-64 API by the build tool. Variants remain opaque.
struct Slot { alignas(void *) unsigned char bytes[8]; };
static_assert(sizeof(void *) == sizeof(Slot));
GDExtensionClassLibraryPtr library;
std::unique_ptr<live::Host> session;
GDExtensionInterfaceClassdbRegisterExtensionClass6 register_class;
GDExtensionInterfaceClassdbRegisterExtensionClassMethod register_method;
GDExtensionInterfaceClassdbUnregisterExtensionClass unregister_class;
GDExtensionInterfaceStringNameNewWithUtf8Chars new_name;
GDExtensionInterfaceStringNewWithUtf8Chars new_string;
GDExtensionInterfaceStringToUtf8Chars utf8;
GDExtensionInterfaceVariantGetType variant_type;
GDExtensionInterfaceVariantGetPtrDestructor destroy;
GDExtensionInterfaceVariantDestroy free_variant;
GDExtensionTypeFromVariantConstructorFunc read_string;
GDExtensionVariantFromTypeConstructorFunc write_string;

struct Name : Slot {
    explicit Name(const char *text) { new_name(this, text); }
    ~Name() { destroy(NAME)(this); }
};

void invoke(void *context,GDExtensionConstStringPtr input, GDExtensionUninitializedStringPtr result) noexcept {
    try {
        auto n = utf8(input, nullptr, 0);
        if (n < 0 || n > SDK_LIMIT) {
            new_string(result, "error input limit\n");
            return;
        }
        std::string request(static_cast<size_t>(n), '\0');
        utf8(input, request.data(), n);
        if (context) {
            auto response=static_cast<live::Host*>(context)->exchange(request);
            new_string(result,response.c_str());
            return;
        }
        std::unique_ptr<char[]> response(new char[SDK_LIMIT + 1]);
        size_t used = 0;
        int code = sdk_exchange_v1(1, request.data(), request.size(), response.get(), SDK_LIMIT, &used);
        if (code == SDK_OK || code == SDK_REQUEST) {
            response[used] = 0;
            new_string(result, response.get());
            return;
        }
    } catch (...) {
        // Never allow an exception to cross a C callback.
    }
    new_string(result, "error bridge failed\n");
}

void call(void *context, GDExtensionClassInstancePtr, const GDExtensionConstVariantPtr *args,
          GDExtensionInt count, GDExtensionVariantPtr result, GDExtensionCallError *error) {
    if (count != 1) {
        *error = {count < 1 ? GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS :
                              GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS, 0, 1};
        return;
    }
    if (variant_type(args[0]) != STRING) {
        *error = {GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT, 0, STRING};
        return;
    }
    Slot input, output;
    read_string(&input, const_cast<void *>(args[0]));
    invoke(context,&input, &output);
    destroy(STRING)(&input);
    free_variant(result);
    write_string(result, &output);
    destroy(STRING)(&output);
    *error = {GDEXTENSION_CALL_OK, 0, 0};
}

void ptrcall(void *context, GDExtensionClassInstancePtr, const GDExtensionConstTypePtr *args,
             GDExtensionTypePtr result) {
    destroy(STRING)(result);
    invoke(context,args[0], result);
}

void init(void *, GDExtensionInitializationLevel level) {
    if (level != GDEXTENSION_INITIALIZATION_SCENE) return;
    Name self("SessionKernel"), parent("RefCounted"), method_name("exchange"),
         arg_name("request"), empty("");
    Slot hint;
    new_string(&hint, "");
    GDExtensionClassCreationInfo6 type{};
    type.is_abstract = true;
    type.is_exposed = true;
    type.free_instance_func = [](void *, GDExtensionClassInstancePtr) {};
    register_class(library, &self, &parent, &type);
    GDExtensionPropertyInfo arg{STRING, &arg_name, &empty, 0, &hint, 6};
    GDExtensionPropertyInfo ret{STRING, &empty, &empty, 0, &hint, 6};
    GDExtensionClassMethodArgumentMetadata metadata{};
    GDExtensionClassMethodInfo method{};
    method.name = &method_name;
    method.call_func = call;
    method.ptrcall_func = ptrcall;
    method.method_flags = GDEXTENSION_METHOD_FLAG_NORMAL | GDEXTENSION_METHOD_FLAG_STATIC;
    method.argument_count = 1;
    method.arguments_info = &arg;
    method.arguments_metadata = &metadata;
    method.has_return_value = true;
    method.return_value_info = &ret;
    register_method(library, &self, &method);
    session=std::make_unique<live::Host>();
    Name play("play_v1");
    method.name=&play;
    method.method_userdata=session.get();
    register_method(library, &self, &method);
    destroy(STRING)(&hint);
}

void done(void *, GDExtensionInitializationLevel level) {
    if (level == GDEXTENSION_INITIALIZATION_SCENE) {
        Name self("SessionKernel");
        unregister_class(library, &self);
        session.reset();
    }
}
} // namespace

#ifdef _WIN32
#define SDK_EXPORT __declspec(dllexport)
#else
#define SDK_EXPORT __attribute__((visibility("default")))
#endif
extern "C" SDK_EXPORT GDExtensionBool session_init(
        GDExtensionInterfaceGetProcAddress get, GDExtensionClassLibraryPtr lib,
        GDExtensionInitialization *out) {
    if (!get || !out || !lib) return false;
    library = lib;
    GDExtensionInterfaceGetGodotVersion version;
    GDExtensionInterfaceGetVariantToTypeConstructor to_type;
    GDExtensionInterfaceGetVariantFromTypeConstructor from_type;
#define LOAD(dst, name) if (!(dst = reinterpret_cast<decltype(dst)>(get(name)))) return false
    LOAD(version, "get_godot_version");
    GDExtensionGodotVersion host{};
    version(&host);
    if (host.major != 4 || host.minor < 7 || host.minor > 8) return false;
    LOAD(register_class, "classdb_register_extension_class6");
    LOAD(register_method, "classdb_register_extension_class_method");
    LOAD(unregister_class, "classdb_unregister_extension_class");
    LOAD(new_name, "string_name_new_with_utf8_chars");
    LOAD(new_string, "string_new_with_utf8_chars");
    LOAD(utf8, "string_to_utf8_chars");
    LOAD(variant_type, "variant_get_type");
    LOAD(destroy, "variant_get_ptr_destructor");
    LOAD(free_variant, "variant_destroy");
    LOAD(to_type, "get_variant_to_type_constructor");
    LOAD(from_type, "get_variant_from_type_constructor");
#undef LOAD
    read_string = to_type(STRING);
    write_string = from_type(STRING);
    if (!read_string || !write_string || !destroy(NAME) || !destroy(STRING)) return false;
    *out = {GDEXTENSION_INITIALIZATION_SCENE, nullptr, init, done};
    return true;
}
