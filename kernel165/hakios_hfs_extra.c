/*
 * The symbol the HFS+ sources take the address of: Apple's XNU declares
 * decmpfs_reset_state in bsd/sys/decmpfs.h, this one does not have it, and
 * the HFS+ sources need it to compile. Nothing writes it here (the
 * compression support is off), so it only has to exist.
 */
int decmpfs_reset_state;
