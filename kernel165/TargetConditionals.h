/*
 * A stand-in for the SDK's TargetConditionals.h.
 *
 * The Apple OSS HFS+ sources expect the SDK's header, which the kernel tree
 * does not have: the kernel is built against XNU's own headers, not an SDK.
 * Only the TARGET_OS_* macros matter here, and the HFS+ compatibility header
 * forces the two it cares about anyway; this one keeps the include in the
 * pinned file working without changing it.
 */
#ifndef _TARGETCONDITIONALS_H_
#define _TARGETCONDITIONALS_H_

#define TARGET_OS_MAC           1
#define TARGET_OS_OSX           0
#define TARGET_OS_IPHONE        1
#define TARGET_OS_IOS           1
#define TARGET_OS_TV            0
#define TARGET_OS_WATCH         0
#define TARGET_OS_BRIDGE        0
#define TARGET_OS_SIMULATOR     0
#define TARGET_OS_EMBEDDED      0
#define TARGET_OS_UIKITFORMAC   0
#define TARGET_OS_MACCATALYST   0
#define TARGET_OS_VISION        0
#define TARGET_OS_DRIVERKIT     0

#endif /* _TARGETCONDITIONALS_H_ */
