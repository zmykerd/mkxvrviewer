# Build PyInstaller `--onefile`

## Prerequisiti

- Python 3.12 o superiore.
- Ambiente virtuale dedicato per ogni OS/architettura.
- Dipendenze installate da `requirements-build.txt`.
- PySide6 e PySide6-Addons fissati a 6.11.3; PyInstaller fissato a 6.22.3 per una build riproducibile con hook Qt noto.

```bash
python -m venv .venv
```

Linux/macOS:

```bash
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
```

## Icone richieste

Mettere nella radice del progetto le tre icone, con questi nomi esatti:

- `icon.png`: risorsa runtime Qt (inclusa con `--add-data`); viene usata da tutte le build per l'icona della finestra.
- `icon.ico`: icona nativa dell'eseguibile Windows.
- `icon.icns`: icona nativa del bundle macOS.

Su Linux il formato ELF non offre un'icona incorporata portabile: l'icona della finestra Qt viene caricata da `icon.png` incluso nel bundle. La stringa `ICON_B64` originale resta invariata come fallback.

## Preflight e build

Dalla directory che contiene `xvr_viewer.py` e le icone:

```bash
python build_onefile.py
```

Il builder verifica che siano importabili i moduli richiesti, compreso `PySide6.QtMultimedia`, verifica `icon.png` e l'icona nativa della piattaforma corrente, aggiunge `icon.png` tra i dati runtime e poi avvia PyInstaller con `--icon` per Windows/macOS. Su macOS verifica l'esistenza di `dist/XVRViewer.app` (output GUI corretto) invece di cercare un eseguibile al livello superiore di `dist/`.

Comando equivalente:

```bash
python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name XVRViewer --collect-all cv2 --collect-all av --collect-all PySide6.QtMultimedia --collect-all cryptography --collect-all keyring --copy-metadata keyring xvr_viewer.py
```

## Cosa viene incluso

- Interprete Python e moduli Python importati.
- OpenCV e le sue librerie/dati raccolti da `--collect-all cv2`.
- PyAV e le librerie FFmpeg presenti nelle wheel PyAV raccolte da `--collect-all av`.
- Qt Multimedia: il sorgente importa direttamente `PySide6.QtMultimedia`; PyInstaller 6.22.3 contiene un hook ufficiale per questo modulo, che usa `add_qt6_dependencies()` per raccogliere dipendenze, binari e dati Qt. `--collect-all PySide6.QtMultimedia` aggiunge una raccolta esplicita.
- Cryptography e Keyring, compresi i metadati Keyring necessari ai backend basati su entry points.

Non serve un hook personalizzato esterno per `PySide6.QtMultimedia` con la versione PyInstaller fissata sopra.

## Build separate e piattaforme

PyInstaller non è un cross-compiler. Occorre eseguire la build su ciascun sistema operativo/architettura di destinazione.

Matrice indicativa delle wheel correnti usate dal file requisiti:

- Windows x64. Windows ARM64 non è incluso nella build standard: la wheel OpenCV corrente usata dal progetto non fornisce il target `win_arm64`.
- Linux x86-64 con glibc 2.34 o superiore.
- Linux ARM64 con glibc 2.39 o superiore.
- macOS 14 o superiore, Intel e Apple Silicon.

Questi limiti derivano dall'intersezione delle wheel Qt/PySide6, PyAV e OpenCV; prima di una release verificare sempre che `pip install -r requirements-build.txt` termini senza compilazioni inattese nell'ambiente target. Altre architetture o sistemi meno recenti richiedono wheel compatibili o build native da sorgente.

Output tipico:

- Windows: `dist/XVRViewer.exe`.
- Linux: `dist/XVRViewer`.
- macOS: `dist/XVRViewer` e `dist/XVRViewer.app` con `--windowed`.

Su macOS il contenitore `.app` è una cartella. L'abbinamento `--onefile --windowed` è possibile, ma PyInstaller lo considera meno efficiente perché il contenuto viene estratto a ogni avvio; inoltre non è adatto alla distribuzione Mac App Store con sandbox. Per una distribuzione macOS firmata/notarizzata valutare una build `--onedir` dentro un `.app`.

## Verifica della build

Prima del packaging:

```bash
python -c "import PySide6.QtCore, PySide6.QtGui, PySide6.QtWidgets, PySide6.QtMultimedia, cv2, numpy, av, cryptography, keyring; print('TUTTI GLI IMPORT OK')"
python -m pip check
```

Dopo il packaging:

1. Avviare il file `dist/` su una macchina pulita con lo stesso OS/architettura.
2. Verificare che il login si apra senza Python installato.
3. Verificare il video e, se presente nel flusso, l'audio di un canale.
4. Provare AUDIO/MUTO su ogni tile.
5. Aprire quattro canali e lasciare il programma attivo per almeno 30 minuti.
6. Provare il salvataggio password `.pass.txt` e la cancellazione del file.
7. Controllare i log utente se si verifica un errore.

Per ispezionare l'archivio onefile usare `pyi-archive_viewer dist/XVRViewer` (su Windows aggiungere `.exe`).

## Limiti del significato di "standalone"

Il bundle contiene Python e le dipendenze applicative/native raccolte da PyInstaller, ma non può incorporare il kernel, i driver GPU/audio, il server grafico, glibc o i servizi audio del sistema operativo. Linux necessita di runtime grafico/audio compatibile; alcune installazioni Windows possono richiedere il Visual C++ Runtime. La macchina di destinazione non deve invece installare Python, PySide6, OpenCV o PyAV separatamente.

Il file `.pass.txt` è un dato utente esterno all'eseguibile e non deve essere distribuito o committato.

## GitHub Actions

La workflow `.github/workflows/build.yml` esegue build native per Linux x86-64 e ARM64, Windows x86-64, macOS Intel e macOS Apple Silicon. Richiede che `icon.png`, `icon.ico` e `icon.icns` siano presenti nella radice del repository. Su push dei tag `v*` crea anche una GitHub Release con i pacchetti e i checksum SHA-256. Consultare il README per i dettagli e i comandi Git.
