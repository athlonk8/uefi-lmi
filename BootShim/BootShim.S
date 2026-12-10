_Head:
  adr   x1, _Payload    /* Set _Entry address */
  b     _Start          /* Jump to the real code */

#if REQUIRES_KERNEL_HEADER == 1
_StackBase:
  .quad FD_BASE         /* Text Offset */

_StackSize:
  /* Keep the upstream semantics: the ABL on this board rejects a header whose
     image_size includes the shim (Load Error), so this stays the bare volume size. */
  .quad FD_SIZE
  .quad 0               /* Flags */
  .quad 0               /* Reserved */
  .quad 0               /* Reserved */
  .quad 0               /* Reserved */
  .ascii "ARM\x64"      /* ARM64 Magic */
  .long 0               /* Reserved */
#endif

/* CopyBlock: one block of \len bytes, a multiple of 16, from \src to \dst; both
   are left past the block. \d1 and \d2 are scratch. The copy runs from the end
   when the destination lies inside the source range: a forward copy would read
   bytes it has already written. The boot loader does not say where it loaded
   the image, so that range is not known here. */
.macro  CopyBlock, src, dst, len, d1, d2, next
  cmp   \dst, \src
  b.ls  7f                      /* destination at or below the source */
  add   \d1, \src, \len
  cmp   \dst, \d1
  b.hs  7f                      /* destination at or past the end of the source */
  add   \src, \src, \len        /* inside the source: from the end */
  add   \dst, \dst, \len
6:
  ldp   \d1, \d2, [\src, #-16]!
  stp   \d1, \d2, [\dst, #-16]!
  subs  \len, \len, #16
  b.ne  6b
  b     \next
7:
  ldp   \d1, \d2, [\src], #16
  stp   \d1, \d2, [\dst], #16
  subs  \len, \len, #16
  b.ne  7b
  b     \next
.endm

_Start:
  mov   x4, x1
  ldr   x5, =FD_BASE
  cmp   x4, x5
  beq   _Entry

#ifdef PAYLOAD_BASE
  /* An optional "XNUP" payload may follow the volume: a tag and a 32-bit size. */
  ldr   x3, =FD_SIZE
  add   x7, x4, x3
  ldr   w2, [x7]
  movz  w3, #0x4E58
  movk  w3, #0x5055, lsl #16
  cmp   w2, w3
  b.ne  _CopyVolume
  ldr   w6, [x7, #4]    /* Payload Size: 32 bits, then the payload follows at once */
  /* Copy the payload itself, not the 8-byte XNUP tag: the destination must
     start with the FAT boot sector the ramdisk driver expects. */
  add   x7, x7, #8
  add   x6, x6, #15     /* Round Up to 16 */
  and   x6, x6, #~15
  movz  x5, #(PAYLOAD_BASE >> 16), lsl #16
  /* The volume goes first when the window covers the volume's source: the
     payload copy would overwrite bytes of the volume that are not copied yet. */
  ldr   x3, =FD_SIZE
  add   x2, x4, x3
  cmp   x5, x2
  b.hs  _CopyPayload
  add   x2, x5, x6
  cmp   x2, x4
  b.hi  _CopyVolumeFirst

_CopyPayload:
  /* x7 is the payload, x5 the window and x6 its length in bytes. */
  CopyBlock x7, x5, x6, x2, x3, _CopyVolume
#endif

_CopyVolume:
  ldr   x5, =FD_BASE
  ldr   x3, =FD_SIZE
  CopyBlock x4, x5, x3, x1, x2, _AtEntry

#ifdef PAYLOAD_BASE
_CopyVolumeFirst:
  ldr   x5, =FD_BASE
  ldr   x3, =FD_SIZE
  CopyBlock x4, x5, x3, x1, x2, _PayloadLast

_PayloadLast:
  movz  x5, #(PAYLOAD_BASE >> 16), lsl #16
  CopyBlock x7, x5, x6, x2, x3, _AtEntry
#endif

_AtEntry:
  ldr   x5, =FD_BASE

_Entry:
  br    x5

_Dead:
  b     _Dead

.text
.align 4

_Payload:
