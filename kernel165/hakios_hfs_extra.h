/*
 * The little that the pinned HFS+ compatibility header does not cover.
 *
 * The HFS+ sources take the address of decmpfs_reset_state, which Apple's
 * XNU declares in bsd/sys/decmpfs.h and this one does not have. The value
 * is only written when the compression support is built, which it is not
 * here, so the symbol is only there to be taken the address of.
 */
#ifndef _HAKIOS_HFS_EXTRA_H_
#define _HAKIOS_HFS_EXTRA_H_

extern int decmpfs_reset_state;

#endif /* _HAKIOS_HFS_EXTRA_H_ */
