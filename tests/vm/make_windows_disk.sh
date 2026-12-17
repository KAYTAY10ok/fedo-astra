#!/usr/bin/env bash
# Create a disk image laid out like a Windows 11 installation, with free space at the end.
# It is NOT a real Windows: the partitions, file names and an EFI program are there so that detection,
# preservation and the boot menu can be tested. Every partition gets a checksum for a later comparison.
# Usage: make_windows_disk.sh make OUT.qcow2 [hibernated]      |  make_windows_disk.sh verify OUT.qcow2
set -euo pipefail
ACTION=$1 IMAGE=$2 STATE=${3:-clean}
WORK=$(mktemp -d /var/tmp/noctis-win.XXXXXX)
LOOP=
cleanup() { mountpoint -q "$WORK/m" && umount "$WORK/m"; [[ -n "$LOOP" ]] && losetup -d "$LOOP"; rm -rf "$WORK"; }
trap cleanup EXIT
mkdir "$WORK/m"
SUMS=$IMAGE.sha256

partitions() { for p in 1 2 3 4; do echo "${LOOP}p$p"; done; }
content_sums() {
  # Partition 1 (EFI) legitimately gains files: only Microsoft's files are compared there.
  mount -o ro "${LOOP}p1" "$WORK/m"; (cd "$WORK/m" && find EFI/Microsoft -type f -print0 | sort -z | xargs -0 sha256sum | sed 's/^/esp /'); umount "$WORK/m"
  for p in 2 3 4; do echo "part$p $(sha256sum < "${LOOP}p$p")"; done
  # Anaconda renames the EFI partition: its name is left out, its position, type and identity are compared.
  for p in 1 2 3 4; do echo "entry$p $(sfdisk -J "$LOOP" | jq -c --argjson i $((p - 1)) '.partitiontable.partitions[$i] | [.start, .size, .type, .uuid] + (if $i == 0 then [] else [.name] end)')"; done
}

if [[ "$ACTION" == make ]]; then
  truncate -s 64G "$WORK/disk.raw"
  sfdisk -q "$WORK/disk.raw" <<PARTS
label: gpt
size=100MiB, type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B, name="EFI system partition"
size=16MiB, type=E3C9E316-0B5C-4DB8-817D-F92DF00215AE, name="Microsoft reserved partition"
size=12GiB, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, name="Basic data partition"
size=700MiB, type=DE94BBA4-06D1-4D40-A16A-BFD50179D6AC, name="Recovery", attrs="RequiredPartition GUID:63"
PARTS
  LOOP=$(losetup -fP --show "$WORK/disk.raw")
  mkfs.vfat -F32 -n SYSTEM "${LOOP}p1" > /dev/null
  mkfs.ntfs -Q -q -L Windows "${LOOP}p3"; mkfs.ntfs -Q -q -L Recovery "${LOOP}p4"
  mount "${LOOP}p1" "$WORK/m"
  mkdir -p "$WORK/m/EFI/Microsoft/Boot" "$WORK/m/EFI/Boot"
  # Any signed EFI program stands in for the Windows boot manager: here, the UEFI shell of OVMF or GRUB.
  stand_in=$(ls /usr/share/edk2/ovmf/Shell.efi /boot/efi/EFI/fedora/grubx64.efi /usr/lib/efi/grub2/*/EFI/fedora/grubx64.efi 2>/dev/null | head -1 || true)
  [[ -n "$stand_in" ]] && cp "$stand_in" "$WORK/m/EFI/Microsoft/Boot/bootmgfw.efi" || head -c 1M /dev/urandom > "$WORK/m/EFI/Microsoft/Boot/bootmgfw.efi"
  cp "$WORK/m/EFI/Microsoft/Boot/bootmgfw.efi" "$WORK/m/EFI/Boot/bootx64.efi"
  head -c 32K /dev/urandom > "$WORK/m/EFI/Microsoft/Boot/BCD"
  umount "$WORK/m"
  ntfs-3g "${LOOP}p3" "$WORK/m" 2>/dev/null || mount -t ntfs3 "${LOOP}p3" "$WORK/m"
  mkdir -p "$WORK/m/Windows/System32/config" "$WORK/m/Users/Test/Documents" "$WORK/m/Program Files"
  head -c 2M /dev/urandom > "$WORK/m/Windows/System32/ntoskrnl.exe"
  head -c 64M /dev/urandom > "$WORK/m/Users/Test/Documents/archive.bin"
  { [[ "$STATE" == hibernated ]] && printf 'HIBR' || printf '\0\0\0\0'; head -c 4M /dev/zero; } > "$WORK/m/hiberfil.sys"
  umount "$WORK/m"; sync
  content_sums > "$SUMS"
  losetup -d "$LOOP"; LOOP=
  qemu-img convert -O qcow2 "$WORK/disk.raw" "$IMAGE"
  echo "created $IMAGE ($(du -h "$IMAGE" | cut -f1)), reference sums in $SUMS"
else
  modprobe nbd max_part=16 2>/dev/null || true
  if [[ -e /dev/nbd0 ]]; then
    qemu-nbd -r -c /dev/nbd0 "$IMAGE"; sleep 1; LOOP=/dev/nbd0
    content_sums > "$WORK/now"; LOOP=; qemu-nbd -d /dev/nbd0 > /dev/null
  else
    # No nbd module: expose the image through FUSE instead of converting it.
    touch "$WORK/raw"; qemu-storage-daemon --blockdev driver=file,node-name=f,filename="$IMAGE",read-only=on \
      --blockdev driver=qcow2,node-name=q,file=f,read-only=on --export type=fuse,id=e,node-name=q,mountpoint="$WORK/raw" --daemonize --pidfile "$WORK/pid"
    LOOP=$(losetup -rfP --show "$WORK/raw"); content_sums > "$WORK/now"; losetup -d "$LOOP"; LOOP=; kill "$(cat "$WORK/pid")"; sleep 1
  fi
  if diff "$SUMS" "$WORK/now"; then echo "PASS: Windows partitions, partition entries and EFI/Microsoft are unchanged (EFI/Boot and the EFI partition name are not compared)"; else echo "FAIL"; exit 1; fi
fi
