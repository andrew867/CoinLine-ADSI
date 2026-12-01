/* Bounded synthetic inputs through the real exported library interfaces. */
#include "k5-int.h"
#include <assert.h>
#include <dlfcn.h>
#include <stdio.h>

static void (*allocation_begin)(size_t);
static void (*allocation_end)(size_t *, size_t *);
static int baseline;

static void fixture(const char *name, const krb5_data *data)
{
    char path[128];
    unsigned char *saved;
    FILE *stream;
    assert(snprintf(path, sizeof(path), "fixtures/%s", name) > 0);
    stream = fopen(path, baseline ? "wbx" : "rb");
    assert(stream != NULL);
    if (baseline) {
        assert(fwrite(data->data, 1, data->length, stream) == data->length);
    } else {
        saved = malloc(data->length + 1);
        assert(saved != NULL);
        assert(fread(saved, 1, data->length + 1, stream) == data->length);
        assert(memcmp(saved, data->data, data->length) == 0);
        free(saved);
    }
    assert(fclose(stream) == 0);
}

static krb5_error_code cammac(krb5_context context, int keyed, int corrupt)
{
    unsigned char key_bytes[32];
    krb5_keyblock key = {0};
    krb5_authdata element = {0}, container = {0}, **unwrapped = NULL;
    krb5_authdata *elements[] = {&element, NULL};
    krb5_cammac cam = {0};
    krb5_verifier_mac verifier = {0};
    krb5_data *encoded_elements = NULL, *encoded_cam = NULL;
    krb5_error_code result;
    size_t i;

    for (i = 0; i < sizeof(key_bytes); i++)
        key_bytes[i] = (unsigned char)i;
    key.enctype = ENCTYPE_AES256_CTS_HMAC_SHA1_96;
    key.length = sizeof(key_bytes);
    key.contents = key_bytes;
    element.ad_type = 42;
    element.length = 3;
    element.contents = (unsigned char *)"LAB";
    cam.elements = elements;
    cam.svc_verifier = &verifier;
    verifier.enctype = key.enctype;
    verifier.kvno = 1;
    assert(encode_krb5_authdata(elements, &encoded_elements) == 0);
    assert(krb5_c_make_checksum(context, keyed ? 0 : CKSUMTYPE_RSA_MD5,
                              &key, KRB5_KEYUSAGE_CAMMAC, encoded_elements,
                              &verifier.checksum) == 0);
    assert((int)krb5_c_is_keyed_cksum(verifier.checksum.checksum_type) == keyed);
    if (corrupt)
        verifier.checksum.contents[0] ^= 1;
    assert(encode_krb5_cammac(&cam, &encoded_cam) == 0);
    fixture(!keyed ? "unkeyed.der" : corrupt ? "keyed-corrupt.der" : "keyed-valid.der", encoded_cam);
    container.ad_type = KRB5_AUTHDATA_CAMMAC;
    container.length = encoded_cam->length;
    container.contents = (unsigned char *)encoded_cam->data;
    result = k5_unwrap_cammac_svc(context, &container, &key, &unwrapped);
    if (result == 0) {
        assert(unwrapped && unwrapped[0] && !unwrapped[1]);
        assert(unwrapped[0]->ad_type == 42 && unwrapped[0]->length == 3);
        assert(memcmp(unwrapped[0]->contents, "LAB", 3) == 0);
    } else {
        assert(unwrapped == NULL);
    }
    krb5_free_authdata(context, unwrapped);
    krb5_free_data(context, encoded_cam);
    krb5_free_data(context, encoded_elements);
    krb5_free_checksum_contents(context, &verifier.checksum);
    return result;
}

static void sequence(krb5_context context, size_t count)
{
    krb5_authdata element = {0}, **elements, **decoded = NULL;
    krb5_data *encoded = NULL, malformed;
    size_t i, reallocs, array_allocations;

    elements = calloc(count + 1, sizeof(*elements));
    assert(elements != NULL);
    element.ad_type = 42;
    element.length = 3;
    element.contents = (unsigned char *)"LAB";
    for (i = 0; i < count; i++)
        elements[i] = &element;
    assert(encode_krb5_authdata(elements, &encoded) == 0);
    fixture(count == 128 ? "sequence-128.der" : "sequence-256.der", encoded);
    allocation_begin(count * sizeof(*elements));
    assert(decode_krb5_authdata(encoded, &decoded) == 0);
    allocation_end(&reallocs, &array_allocations);
    assert(decoded != NULL);
    for (i = 0; i < count; i++) {
        assert(decoded[i] && decoded[i]->ad_type == 42 && decoded[i]->length == 3);
        assert(memcmp(decoded[i]->contents, "LAB", 3) == 0);
    }
    assert(decoded[count] == NULL);
    /* Both versions append a terminating pointer after decoding the sequence. */
    assert(reallocs == (baseline ? count + 1 : 1));
    assert(array_allocations == (baseline ? 0 : 1));
    printf("{\"elements\":%zu,\"der_bytes\":%u,\"realloc_calls\":%zu,"
           "\"sequence_callocs\":%zu}", count, encoded->length, reallocs, array_allocations);
    krb5_free_authdata(context, decoded);
    decoded = NULL;
    malformed = *encoded;
    malformed.length--;
    assert(decode_krb5_authdata(&malformed, &decoded) != 0 && decoded == NULL);
    malformed = *encoded;
    malformed.data[0] ^= 1;
    assert(decode_krb5_authdata(&malformed, &decoded) != 0 && decoded == NULL);
    malformed.data[0] ^= 1;
    krb5_free_data(context, encoded);
    free(elements);
}

int main(int argc, char **argv)
{
    krb5_context context = NULL;
    krb5_error_code unkeyed, valid, invalid;
    Dl_info loaded;
    assert(argc == 2);
    assert(!strcmp(argv[1], "baseline") || !strcmp(argv[1], "patched"));
    baseline = !strcmp(argv[1], "baseline");
    allocation_begin = dlsym(RTLD_DEFAULT, "allocation_begin");
    allocation_end = dlsym(RTLD_DEFAULT, "allocation_end");
    assert(allocation_begin && allocation_end);
    assert(dladdr((void *)k5_unwrap_cammac_svc, &loaded) && loaded.dli_fname);
    assert(krb5_init_context(&context) == 0);
    valid = cammac(context, 1, 0);
    invalid = cammac(context, 1, 1);
    unkeyed = cammac(context, 0, 0);
    assert(valid == 0 && invalid == KRB5KRB_AP_ERR_BAD_INTEGRITY);
    assert(unkeyed == (baseline ? 0 : KRB5KRB_AP_ERR_BAD_INTEGRITY));
    printf("{\"mode\":\"%s\",\"loaded_library\":\"%s\",\"cammac\":{"
           "\"keyed_valid\":%d,\"keyed_corrupt\":%d,\"unkeyed\":%d},\"sequences\":[",
           argv[1], loaded.dli_fname, valid, invalid, unkeyed);
    sequence(context, 128);
    printf(",");
    sequence(context, 256);
    printf("]}\n");
    krb5_free_context(context);
    return 0;
}
