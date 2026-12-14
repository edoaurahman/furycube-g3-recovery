# Furycube G3 recovery: `a745:0033 Beken HID Mouse`

Recovery untuk mouse **Furycube G3** (OEM Xenta, chip Beken BK3633) yang tiba-tiba mati:

- LED mati, dongle 2.4G tidak tersambung, cursor tidak bergerak.
- Saat dicolok kabel, mouse muncul sebagai `a745:0033 Beken HID Mouse`, bukan `1d57:2266 BEKEN G3`.
- Factory reset dengan kombinasi tombol dan cabut-colok tidak menolong.

Kemungkinan juga berlaku untuk mouse lain berbasis BK3633 di platform Xenta `1d57` (Attack Shark X/G series, VortexSeries, dll.), tapi belum dicoba.

## Diagnosis

```
$ lsusb | grep -iE '1d57|a745'
Bus 001 Device 023: ID a745:0033 Beken HID Mouse
```

Report descriptor-nya hanya berisi satu kanal vendor IN/OUT 64 byte, tanpa X/Y. Karena itu kernel hanya membuat `hidraw`, tanpa `event`/`mouse`.

**`a745:0033` adalah bootloader USB HID bawaan chip BK3633.** Mouse tidak mati total, firmware-nya hanya tidak dijalankan. Buktinya, updater resmi Kysona M600 (`Update.exe`, chip yang sama) mengandung:

```c
hid_enumerate(0xa745, 0x33);                  // cari bootloader
hid_write(h, {00, 01 E0 FC 01 ...}, 0x41);    // frame boot-protocol Beken
// balasan yang diharapkan: 04 0E 05 01 E0 FC ...
```

Protokolnya sama dengan Beken UART boot protocol (`01 E0 FC <len> <cmd> ...`), hanya dibungkus HID 64 byte.

## Penyebab (kasus ini)

Mouse dikonfigurasi lewat feature report HID dari Linux. Write ke report `0x07` (belum terdokumentasi, isinya tebakan) membuat firmware jatuh ke bootloader setiap kali menyala.

**Jangan kirim report selain `0x04 0x05 0x06 0x08 0x09`** ke mouse ini. Daftar report yang aman ada di [furycube-g3-linux-bridge](https://github.com/HeyDSN/furycube-g3-linux-bridge/blob/main/docs/PROTOCOL.md).

## Recovery

Colok mouse pakai kabel, lalu:

```sh
sudo python3 g3_recover.py            # deteksi otomatis /dev/hidrawN milik a745:0033
lsusb | grep -iE '1d57|a745'          # harus kembali 1d57:2266
```

Output saat berhasil:

```
link: 04 0e 05 01 e0 fc 01 00
crc : 04 0e 08 01 e0 fc 10 76 7e 77 2e 00
```

Setelah itu perangkat lepas dari USB lalu muncul lagi sebagai `1d57:2266 BEKEN G3` dengan input mouse normal.

Script hanya mengirim dua perintah **read-only**:

| cmd | frame | arti |
|---|---|---|
| `0x00` | `01 E0 FC 01 00` | link check, balas `04 0E 05 01 E0 FC 01 00` |
| `0x10` | `01 E0 FC 09 10 <start u32le> <end u32le>` | CRC flash `0x0..0xFFF` |

Script tidak pernah erase atau write flash. Tidak ada perintah reboot resmi yang terbukti bekerja: `0x0E A5` (Reboot di protokol UART) tidak berpengaruh. Mouse keluar dari bootloader setelah perintah CRC (penyebab pastinya belum diketahui, tapi sudah terbukti di hardware).

## Yang belum diketahui / jangan dicoba

- Membaca flash (`0x09` FlashRead4K) lewat HID gagal; balasannya hanya header `04 0e ff 01 e0 fc f4 07 00 09 06 ...`. Jadi backup firmware belum bisa dibuat.
- Erase/write (`0x0A`, `0x0B`, `0x06`, `0x07` di boot protocol) **jangan** dicoba tanpa file firmware G3 asli. Firmware G3 tidak dipublikasikan dan tidak ada di installer FURYCUBE HUB.
- Kalau `g3_recover.py` tidak berhasil, hubungi support Furycube dan sebutkan "bootloader `a745:0033`".

## Tool tambahan

Butuh akses ke hidraw (udev rule `MODE="0666"` untuk `1d57:fa60`/`1d57:2266`, atau `sudo`).

**`g3_poll.py`**: baca/set polling rate lewat dongle atau kabel. Hanya memakai report `0xA0` (read handshake) dan `0x06` (polling), dengan format yang sama seperti web driver resmi (inputdrv.com).

```sh
python3 g3_poll.py                 # lihat rate (dongle dulu, lalu kabel)
python3 g3_poll.py --usb 1000      # set 125/250/500/1000 lewat kabel
```

Kode: `125=8, 250=4, 500=2, 1000=1`, paket `06 09 01 <kode> <~kode> 00 00 00 00`. Membaca sudah diverifikasi di hardware; menulis belum.

Catatan: selama kabel tercolok, mouse mematikan link 2.4G-nya. Untuk konfigurasi lewat dongle, cabut kabel dulu.

**`g3_jitter.py`**: ukur rate dan jeda laporan mouse untuk mendiagnosis gerakan patah-patah di mode dongle.

```sh
python3 g3_jitter.py /dev/hidraw1 60   # gerakkan mouse terus selama 60 detik
```

Contoh hasil sehat di 1000 Hz: `rate 988 Hz  jeda median 1.00 ms  p99 1.08 ms  macet(>20ms) 1x`. Kalau rate jauh di bawah polling atau `macet` puluhan kali, kemungkinan ada interferensi 2.4 GHz. Pindahkan dongle dekat mouse dan jauh dari adapter WiFi/USB 3.0.

Kalau gerakan terasa patah saat menggeser lurus, matikan **Line Straightening** (angle snapping) di web driver.

## Referensi

- Kysona M600 / Attack Shark X3 upgrade tool (BK3633, `a745:0033`): <https://github.com/SLAzurin/attack-shark-x3-fix>
- Beken boot protocol: <https://github.com/OpenBekenIOT/hid_download_py/blob/master/bkutils/boot_protocol.py>
- Protokol konfigurasi G3: <https://github.com/HeyDSN/furycube-g3-linux-bridge/blob/main/docs/PROTOCOL.md>

Tidak berafiliasi dengan Furycube atau Beken. Gunakan dengan risiko sendiri.
