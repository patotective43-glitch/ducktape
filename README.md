# DuckTape

Descarga el audio (MP3, M4A, WAV, FLAC) o el vídeo (MP4) de enlaces de YouTube. Pegas los enlaces, eliges carpeta y pulsas Descargar.

## Instalar

1. Descarga `DuckTape-x.y.z-Setup.exe` de la [última versión](https://github.com/patotective43-glitch/ducktape/releases/latest).
2. Ábrelo. Si Windows avisa con «Windows protegió su PC», pulsa **Más información** y luego **Ejecutar de todas formas** (el instalador no está firmado con certificado de pago).
3. La primera vez que se abre, la app descarga sus componentes (yt-dlp, ffmpeg y deno, unos 200 MB). Solo pasa una vez.

No hace falta tener Python ni nada instalado. Se instala solo para tu usuario, sin permisos de administrador.

## Qué hace sola

- **Al abrirse** actualiza yt-dlp, la pieza que habla con YouTube. Si YouTube cambia algo, normalmente basta con cerrar y volver a abrir la app.
- **Cada dos semanas** actualiza deno, que yt-dlp necesita para YouTube.
- **Si hay una versión nueva de DuckTape** en GitHub, la descarga al abrirse y se instala sola en cuanto no haya descargas en marcha. Después se vuelve a abrir. Si no hay conexión, lo intenta la próxima vez.
- **Si las descargas fallan siempre**, el botón **Reparar componentes** vuelve a descargarlo todo.

Los componentes, los ajustes y el registro de errores (`registro.txt`) están en `%LOCALAPPDATA%\DuckTape`.

## Publicar una versión nueva

Necesitas Python 3.12 o posterior, `pip install -r requirements.txt` e [Inno Setup 6](https://jrsoftware.org/isinfo.php).

1. Sube el número en `ducktape/config.py` (`VERSION = "1.0.1"`).
2. Compila:
   ```powershell
   .\build.ps1
   ```
   Deja el instalador en `dist\DuckTape-1.0.1-Setup.exe`.
3. Publica la release con la etiqueta `v1.0.1` y adjunta el instalador:
   ```powershell
   gh release create v1.0.1 dist\DuckTape-1.0.1-Setup.exe --title "DuckTape 1.0.1" --notes "Qué cambia"
   ```

La app compara su versión con la etiqueta de la última release y busca un archivo adjunto que termine en `Setup.exe`. En cuanto publiques, cada copia instalada se actualizará la próxima vez que se abra, así que prueba bien el instalador antes.

## Probar sin compilar

```powershell
pip install -r requirements.txt
python run.py
```

## Licencias

Las fuentes Fredoka y Nunito se distribuyen bajo la SIL Open Font License (ver `assets/fonts`), renombradas como «DuckTape Display» y «DuckTape Text». Los componentes que descarga la app tienen sus propias licencias: yt-dlp (Unlicense), FFmpeg (GPL) y deno (MIT).

Hecho por ducktectif.
