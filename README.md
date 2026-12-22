# Printer Tools

Aplikasi untuk mengatur printer thermal (58 mm / 80 mm) lewat **USB, Serial/Bluetooth (port COM), dan
Ethernet**. Berjalan di **Windows, Ubuntu, dan Lubuntu**. Perintahnya sama dengan Printer Tools V3.2;
rinciannya ada di [docs/PROTOCOL.md](docs/PROTOCOL.md).

## Fitur

- Self-test, factory reset, print mode, beep, cutter, density, serial baud, font
- Bluetooth: nama, password, baud rate
- Ethernet: baca dan ubah IP, subnet mask, gateway, MAC
- Kirim data hex mentah

## Windows

Butuh [Python 3.8+](https://www.python.org/downloads/). Klik dua kali `run-windows.bat`.

Untuk membuat satu file `dist\PrinterTools.exe` yang berjalan tanpa Python:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build-windows.ps1
```

## Ubuntu / Lubuntu

### Paket .deb

```bash
sh scripts/build-deb.sh
sudo apt install ./dist/printer-tools_1.0.0_all.deb
sudo usermod -aG lp,dialout $USER   # akses printer; logout lalu login lagi
```

Buka **Printer Tools** dari menu aplikasi atau ketik `printer-tools`. Untuk menghapus: `sudo apt remove printer-tools`.

### Tanpa .deb

```bash
sh scripts/install-linux.sh   # sekali saja, lalu logout dan login lagi
./run-linux.sh
```

Skrip ini memasang `python3-tk` dan `python3-serial`, memberi user akses ke printer (grup `lp` dan
`dialout`), dan menambahkan Printer Tools ke menu aplikasi.

Printer Bluetooth di Linux perlu dipasangkan dulu, lalu dibuatkan port serial:

```bash
sudo rfcomm bind 0 AA:BB:CC:DD:EE:FF   # alamat printer; port menjadi /dev/rfcomm0
```

## Cara pakai

1. Pilih port: `USB`, `Ethernet`, atau port serial. Tekan **Refresh** jika printer baru dicolok.
2. Tekan **Connect**.
3. Pilih nilai, lalu tekan tombol di sebelahnya. Byte yang terkirim tampil di log.

Untuk Bluetooth, pilih **Version** sesuai yang tercetak di halaman self-test.

## Tes

```bash
python -m unittest                                              # Linux tanpa layar: xvfb-run -a python3 -m unittest
python -m tests.compare_with_original Printer_tools_V3.2.exe   # Windows: bandingkan dengan exe asli
```
