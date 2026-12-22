# Protokol Printer Tools V3.2

Hasil analisis `Printer_tools_V3.2.exe` (x86, MFC42, SHA-256
`65D14CBBD9E73253847AE6D3D387DC3460283FAC2F1A2516DD7866E64B4C3938`). Semua angka heksadesimal.
Kolom terakhir adalah alamat fungsi di exe asli.

## Fungsi printer (Serial, USB, Ethernet)

| Fungsi | Byte | Nilai | Alamat |
|---|---|---|---|
| Self-test page | `1F 11 04` | | 405260 |
| Factory reset | `1F 1B 19` | | 405D20 |
| Print mode | `1B 4E 03 n` | 0 = ASCII, 1 = Chinese | 4053E0 |
| Beep | `1F 1B 11 n` | 0 = OFF, 1 = ON | 405590 |
| Cutter | `1F 1B 12 n` | 0 = OFF, 1 = ON | 405740 |
| Print density | `1B 4E 04 n` | 1 (terang) sampai 4 (gelap) | 4058F0 |
| Serial baud | `1B 4E 01 n` | 1 = 9600, 2 = 19200, 3 = 38400, 4 = 57600, 5 = 115200 | 405B00 |
| Font | `1F 1B 1F FA n` | 0 = Font 1, 1 = Font 2, 2 = Font 3 | 405EA0 |
| Hex Send | byte apa adanya | | 403D20 |

## Bluetooth (Serial, USB)

`pos` adalah posisi BT: 1, atau 2 jika "BT Position 2" dipilih (hanya pada versi M58).
Versi **MN** tidak memakai byte `pos`.

| Fungsi | Byte | Alamat |
|---|---|---|
| Set nama (maks. 20 byte) | `1F 11 08 [pos] len nama` | 403210 |
| Set password (maks. 10 byte) | `1F 11 09 [pos] len password` | 4033C0 |
| Cetak password | `1F 11 0A [pos]` | 403570 |
| Cetak baud rate | `1F 11 0B [pos]` | 403F20 |
| Set baud rate, selain MN | `1F 11 0C pos n` | 4036C0 |
| Set baud rate, MN | `1F 11 0C len teks` | 4036C0 |

`n`: 1 = 9600, 2 = 19200, 3 = 38400, 4 = 57600, 5 = 115200, 6 = 460800, 7 = 921600.
Untuk MN, `teks` adalah ASCII: `9600,0,0` pada BT2.0 atau `9600` pada BT4.0.

## Jaringan (Ethernet, TCP port 9100)

| Fungsi | Byte | Alamat |
|---|---|---|
| Baca setelan | `10 04 13`, balasan 18 byte: IP (4), mask (4), gateway (4), MAC (6) | 402490 |
| Set IP | `1F 1B 1D 00 a b c d` | 404290 |
| Set subnet mask | `1F 1B 1D 01 a b c d` | 4045C0 |
| Set gateway | `1F 1B 1D 02 a b c d` | 4048D0 |
| Set MAC | `1F 1B 18` + 6 byte | 404BE0 |

## Koneksi

- **Serial:** 8N1, kontrol aliran CTS. Port dibuka ulang setelah setiap perintah.
- **USB:** antarmuka `usbprint.sys` `{28D78FAD-5A12-11D1-AE5B-0000F803A8C2}`, ditulis langsung tanpa
  driver printer. Exe asli selalu memakai perangkat pertama yang ditemukan.
- **Ethernet:** satu koneksi TCP baru untuk setiap perintah.
- Setelah Set MAC, exe asli menjalankan `cmd.exe /c arp -d`.

## Perbedaan yang disengaja

- Semua port serial dan semua printer USB bisa dipilih, bukan hanya COM1-COM4 dan USB pertama.
- Hex Send menerima sampai 1024 byte. Exe asli menghitung panjang dalam 1 byte, sehingga salah mulai 256 byte.
- Konfirmasi sebelum factory reset dan sebelum mengubah IP, mask, gateway, atau MAC.
- Batas waktu 3 detik. Exe asli bisa macet lebih dari satu menit.
- `arp -d` tidak dijalankan, karena menghapus tabel ARP komputer dan butuh hak administrator. Jika printer
  tidak terjangkau setelah MAC diganti, jalankan `arp -d` (Windows) atau `sudo ip neigh flush all` (Linux).

## Verifikasi

- 120 perintah dibandingkan langsung antara exe asli dan aplikasi ini (`tests/compare_with_original.py`):
  semuanya identik.
- Semua fungsi hasil dekompilasi Ghidra yang membuka perangkat, mengirim data, atau menjalankan program
  sudah tercakup di dokumen ini.
