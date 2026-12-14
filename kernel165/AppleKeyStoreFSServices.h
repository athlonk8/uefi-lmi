/*
 * A stand-in for the SDK's AppleKeyStore interface.
 *
 * The HFS+ sources' own header names it, and the kernel tree has no
 * AppleKeyStore: the port's glue stands in for it, and the calls into it
 * are compiled out with CONFIG_PROTECT off, so only the types are needed.
 */
#ifndef _APPLEKEYSTORE_APPLEKEYSTOREFSSERVICES_H_
#define _APPLEKEYSTORE_APPLEKEYSTOREFSSERVICES_H_

#include <sys/types.h>

#define AKS_KEY_LENGTH 32

typedef uint32_t aks_cred_t;
typedef uint32_t cp_key_class_t;
typedef uint8_t aks_raw_key_t[AKS_KEY_LENGTH];
typedef uint8_t aks_wrapped_key_t[AKS_KEY_LENGTH];

#endif /* _APPLEKEYSTORE_APPLEKEYSTOREFSSERVICES_H_ */
