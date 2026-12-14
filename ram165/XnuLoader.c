#include <Uefi.h>
#include <Library/BaseLib.h>
#include <Library/UefiLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/UefiRuntimeServicesTableLib.h>
#include "XnuLoader.h"
#include "RamLoader.h"

VOID
XnuLoaderMain (VOID)
{
  EFI_HANDLE Image = NULL;
  EFI_STATUS Result;
  Print (L"lmi 20F66 / RAM / waiting for USB\r\n");
  Result = gBS->LoadImage (FALSE, gImageHandle, NULL, RamLoader, sizeof (RamLoader), &Image);
  if (!EFI_ERROR (Result)) {
    Result = gBS->StartImage (Image, NULL, NULL);
  }
  Print (L"RAM loader returned %r\r\n", Result);
  gBS->Stall (20000000);
  gRT->ResetSystem (EfiResetShutdown, EFI_SUCCESS, 0, NULL);
  CpuDeadLoop ();
}
