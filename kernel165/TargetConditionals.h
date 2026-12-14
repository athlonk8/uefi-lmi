/*
 * A stand-in for the SDK's TargetConditionals.h.
 *
 * The Apple OSS HFS+ sources expect the SDK's header, which the kernel tree
 * does not have: the kernel is built against XNU's own headers, not an SDK.
 *
 * The values are the macOS SDK's, which is what the HFS+ sources expect to
 * be compiled against: the encoding converter interface (hfs_encodings.h)
 * is declared only when TARGET_OS_IPHONE is not set, and the filesystem
 * itself does not look at any of these.
 */
#ifndef _TARGETCONDITIONALS_H_
#define _TARGETCONDITIONALS_H_

#define TARGET_OS_MAC           1
#define TARGET_OS_OSX           1
#define TARGET_OS_IPHONE        0
#define TARGET_OS_IOS           0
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
