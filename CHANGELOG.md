# Changelog

## In sviluppo

- Nuovo **py-IconExtract** (`py_iconextract.py`, `build_iconextract.bat`):
  estrae tutte le icone di un eseguibile in
  `alternative-icons\<nome>\1.ico, 2.ico…` (`1.ico` = icona dell'exe).
  Incluso nello zip di release.
- `.gitignore`: le icone estratte in `alternative-icons\` non vengono
  versionate (restano `pen.ico` e `xdrive.ico`).

## 1.0 (2026-12-08)

Prima release di py-Launcher, il launcher di py-PenPack.

- Porting completo di X-Launcher 1.5.4 (`x-launcher.au3`, `x-udf.au3`,
  `x-registry.au3`, `image_get_size.au3`) in un unico file Python,
  `py_launcher.py`.
- Nomi INI, parametro, variabile d'ambiente e `.cfg` doppi (`py-` / `X-`).
- Messaggi con il nome py-PenPack al posto di winPenPack (fumetto dell'area
  di notifica, titolo del Java Installer).
- JavaGet: il download automatico è disattivato (server dell'originale
  dismesso).
- Solo Windows 10 e 11 a 64 bit: niente 32 bit (l'originale era a 32 bit).
- `build.bat`: compilazione bytecoded in un solo exe con PyInstaller, icona
  predefinita in `icon\` o alternativa da `alternative-icons\`.
- Verificato con un confronto diretto con l'originale su Zen Browser: stessa
  riga di comando, stessi file scritti, stesso ambiente (a parte le variabili
  che dipendono dai 64 bit).
