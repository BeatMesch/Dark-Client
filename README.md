<h1 align="center">Dark Client</h1>

<p align="center">
  <b>Darmowy launcher Minecraft w Pythonie.</b><br>
  Instancje, mody z Modrinth, skiny, serwery, statystyki i doktor od crashów —<br>
  wszystko w jednej ciemnej aplikacji, bez konta Microsoft (tryb offline).
</p>

<p align="center">
  <a href="https://github.com/BeatMesch/Dark-Client/releases/download/v2.1/dark_client.py"><b>⬇️ Pobierz Dark Client (wersja 2.1)</b></a>
  ·
  <a href="https://github.com/BeatMesch/Dark-Client/releases">Wszystkie wydania</a>
</p>

<p align="center">
  <img src="screenshots/screenshot-home.svg" alt="Ekran główny Dark Client" width="800">
</p>

---

## ✨ Co potrafi

**▶ Graj**
Ekran główny z nickiem, wyborem instancji i wielkim przyciskiem **GRAJ**. Pod spodem kafelki ze statystykami wybranej instancji (czas gry, sesje, ostatnio grano, dodatki), suwak RAM z przyciskiem **⚡ Auto**, który sam dobiera pamięć do wersji gry i liczby modów, oraz nowości z Minecrafta prosto od Mojanga. Po uruchomieniu gry launcher może się zamknąć, zminimalizować albo zostać — mały proces-opiekun pilnuje czasu gry i po zakończeniu ponownie otwiera Dark Client, więc launcher nie zjada zasobów podczas grania. Jest też przypomnienie o przerwie po ustawionej liczbie minut.

**▣ Instancje**
Każda instancja ma osobne mody, światy i ustawienia. Tworzenie instancji dla dowolnej wersji Minecrafta z loaderem **Vanilla, Fabric, Forge, Quilt albo NeoForge** (instalacja automatyczna). Do tego: duplikowanie, eksport i import `.zip`, udostępnianie instancji kodem, punkty przywracania (snapshoty), backup wszystkich światów, naprawa instalacji, porównywanie modów między instancjami, skrót na pulpicie i notatki do instancji.

**◈ Dodatki i ✚ Modrinth**
Wbudowana przeglądarka **Modrinth**: mody, paczki modów, paczki zasobów i shadery instalowane jednym kliknięciem do wybranej instancji, z sortowaniem (pobrania, trafność, najnowsze…) i wyszukiwaniem. Zakładka Dodatki pokazuje zainstalowane pliki, pozwala je włączać, wyłączać i usuwać, a aktualizacje modów sprawdzają się same przy starcie launchera.

**☰ Wersje**
Wszystkie wersje Minecrafta — od Alfy i Bety, przez snapshoty, po najnowsze stabilne wydania.

**☺ Skiny**
Własny skin widoczny w grze (przez CustomSkinLoader albo paczkę zasobów dla Vanilli), podgląd 3D z obracaniem myszką i autoobrotem, wariant slim/classic, pobieranie skina po nicku, biblioteka skinów z popularnymi graczami, ulubionymi i galerią MineSkin. Skin przypisuje się do nicku, więc każdy profil ma swój wygląd.

**⌁ Serwery**
Ściąga z adresami IP ulubionych serwerów ze statusem na żywo (liczba graczy, ping, MOTD) i dołączaniem jednym kliknięciem.

**◍ Światy i kopie zapasowe**
Zarządzanie światami ze wszystkich instancji: informacje o świecie (tryb gry, wersja, rozmiar, czas gry — czytane prosto z `level.dat`), kopie zapasowe i przywracanie.

**▤ Zrzuty ekranu**
Galeria screenshotów ze wszystkich instancji w jednym miejscu.

**▥ Statystyki**
Wszystko o Twojej grze: czas gry, sesje, mapa aktywności, statystyki ze światów (zabójstwa, wykopane bloki, przebyty dystans…), osiągnięcia launchera i podsumowanie rozgrywki.

**›_ Konsola**
Logi z uruchomionej gry na żywo, a po crashu — **doktor od crashów**: analizuje log, rozpoznaje typowe przyczyny (za mało RAM, za stara Java, brakujący mod, duplikat moda, konflikt mixinów…) i proponuje naprawę jednym kliknięciem. Gdy winowajca jest nieznany, kreator **„Znajdź winowajcę”** wyłącza mody połówkowo (bisekcja), aż znajdzie ten psujący grę.

**⚙ Ustawienia**
Kolor akcentu (osiem gotowych albo własny), domyślny RAM i presety JVM (Wydajny G1GC, Mały RAM), własna ścieżka Javy, rozdzielczość okna gry, zachowanie po uruchomieniu, automatyczne kopie światów, przypomnienie o przerwie, czyszczenie zbędnych plików i ustawienia gry (FPS, zasięg renderowania, FOV) edytowane bez wchodzenia do gry — z synchronizacją między instancjami.

**⌨️ Paleta poleceń**
**Ctrl+K** otwiera wyszukiwarkę akcji, zakładek i instancji — jak w nowoczesnych edytorach kodu.

<p align="center">
  <img src="screenshots/screenshot-modrinth.svg" alt="Przeglądarka Modrinth w Dark Client" width="800">
</p>

<p align="center">
  <img src="screenshots/screenshot-instances.svg" alt="Zakładka Instancje" width="800">
</p>

---

## 📥 Instalacja

Wymagania: **Python 3.10+** (z tkinterem — na Windows jest w standardowej instalacji z [python.org](https://www.python.org/downloads/)) oraz **Java** odpowiednia dla wybranej wersji Minecrafta (launcher potrafi pobrać ją automatycznie przez minecraft-launcher-lib).

1. Pobierz `dark_client.py` ze [strony wydań](https://github.com/BeatMesch/Dark-Client/releases).
2. Uruchom:

```bash
python dark_client.py
```

Brakujące biblioteki (`customtkinter`, `minecraft-launcher-lib`, `requests`, `pillow`) zainstalują się same przy pierwszym starcie. Jeśli wolisz zainstalować je ręcznie:

```bash
pip install -r requirements.txt
python dark_client.py
```

Dane launchera (instancje, światy, skiny, ustawienia) zapisują się w folderze `~/.dark_client` w katalogu domowym użytkownika.

> Dark Client działa w **trybie offline** — nie loguje się na konto Microsoft. Tryb wieloosobowy działa na serwerach z wyłączonym `online-mode` oraz w sieci LAN. Do gry na oficjalnych serwerach potrzebujesz oryginalnego konta i launchera Mojanga.

---

## 🛠️ Uruchomienie ze źródeł

```bash
git clone https://github.com/BeatMesch/Dark-Client.git
cd Dark-Client
pip install -r requirements.txt
python dark_client.py
```

Cała aplikacja to jeden plik `dark_client.py` (ok. 4800 linii) — łatwo go przejrzeć, zmienić i udostępnić dalej.

---

## 🧱 Technologie

- [Python](https://www.python.org) + [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) — interfejs
- [minecraft-launcher-lib](https://github.com/BobDotCom/minecraft-launcher-lib) — instalowanie wersji i uruchamianie gry
- [Modrinth API](https://docs.modrinth.com) — mody, paczki, zasoby i shadery
- [Pillow](https://python-pillow.org) — skiny, podgląd 3D i grafiki
- [requests](https://requests.readthedocs.io) — komunikacja z API

---

## 💬 Discord

Pytania, pomysły i pomoc: https://discord.gg/MVqdFVqa35

---

## ⚖️ Zastrzeżenia

Dark Client nie jest produktem Mojanga ani Microsoftu i nie jest z nimi powiązany. Minecraft jest znakiem towarowym Mojang AB. Launcher nie omija zabezpieczeń gry — działa w trybie offline, a pliki gry pobiera z oficjalnych serwerów Mojanga.

## 📄 Licencja

[MIT](LICENSE)
