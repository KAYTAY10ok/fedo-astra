#!/bin/sh
# Lists the sensors exposed by the kernel, one "kind|label|path" record per line.
# Read-only; run once, when the first monitor becomes visible.

first_line() { [ -r "$1" ] && head -n1 "$1" 2>/dev/null; }

for chip in /sys/class/hwmon/hwmon*; do
    [ -d "$chip" ] || continue
    name=$(first_line "$chip/name")
    for input in "$chip"/temp*_input "$chip"/fan*_input "$chip"/power*_average "$chip"/power*_input; do
        [ -r "$input" ] || continue
        base=${input%_*}
        label=$(first_line "${base}_label")
        kind=${base##*/}
        kind=${kind%%[0-9]*}
        echo "$kind|$name${label:+ $label}|$input"
    done
done

for nic in /sys/class/net/*; do
    [ -e "$nic/device" ] && echo "nic|${nic##*/}|"
done

if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
    echo "gpu|nvidia|NVIDIA"
    exit 0
fi

for device in /sys/class/drm/card[0-9]/device; do
    [ -r "$device/gpu_busy_percent" ] || continue
    product=$(first_line "$device/product_name")
    echo "gpu|amdgpu|${product:-AMD Radeon}"
    echo "gpufile|busy|$device/gpu_busy_percent"
    [ -r "$device/mem_info_vram_used" ] && echo "gpufile|vramUsed|$device/mem_info_vram_used"
    [ -r "$device/mem_info_vram_total" ] && echo "gpufile|vramTotal|$device/mem_info_vram_total"
    for input in "$device"/hwmon/hwmon*/temp1_input; do [ -r "$input" ] && echo "gpufile|temp|$input"; done
    for input in "$device"/hwmon/hwmon*/power1_average; do [ -r "$input" ] && echo "gpufile|power|$input"; done
    break
done
exit 0
