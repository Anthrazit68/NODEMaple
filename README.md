# NODEMaple

NODEMaple consists of a set of Maple workbooks and a library for structural design based on the Eurocode.

Currently the main development of the workbooks is focused on "Eurocode 5: Design of timber structures" with the Norwegian Annex.

If new to Maple, it is recommended to take a quick introduction tour through the software before using NODEMaple.

## Why NODE...?

The NODE prefix of the filenames is meant as a credit to my employer NODE rådgivende ingeniører AS, situated on the Norwegian west coast.

For more information see https://www.node.no.

NODE rådgivende ingeniører AS does neither own this software nor is legally responsible in any way.

# Download and Installation
## Download
- Releases can be downloaded from Codeberg https://codeberg.org/Anthrazit68/NODEMaple (branch `main` and its release tags).
- Development takes place on GitHub https://github.com/Anthrazit68/NODEMaple (all branches, including work in progress). The two are not mirrored: Codeberg is updated at each release.
## Maple
- A valid license of Maple (see https://www.maplesoft.com/products/Maple/) is required to run this software. Usually the latest release of the program is required.
- Before running the workbooks, the NODElibrary package needs to be installed or updated. This is done by running "Install NODELibrary.mw" once.
- After installing the library, it is recommended to exit Maple and start the program again.
- Calculation sheets
  - NODETimber.maple: timber design
  - NODESteel_basic.maple: steel material and profile properties
  - NODEConcrete_basic.maple: concrete material properties
  - NODEStatics.maple: static calculation example

## Grasshopper
- NODELibrary has to be installed first (see Maple installation above)
- A valid license of Rhino (https://www.rhino3d.com) and Grasshopper is required to run Grasshopper components (in addition to a valid Maple license).
- The Grasshopper components use the newest installed Maple. To choose a version, create the file **%APPDATA%\NODEMaple\settings.json** with the content `{"maple_version": "2026"}`, or connect the component input "maple_version". The environment variable MAPLE is not used (and is best not set, as it makes Maple start the wrong version).
- Copy NODEMaple\Grasshopper\userobjects folder to UserObjects folder (File - Special Folders - User Object folder)
- It is recommended to open and go through the delivered example files. Start Rhino and Grasshopper, and open them in the /Grasshopper/examples folder.
  - "NODEMaple Properties.gh": material and section properties for timber, steel and concrete material
  - "NODEMaple Timberdesign.gh": structural timber design according to EC5, norwegian NA
  - "NODEMaple TimberFastenerDesign.gh": timber connections with fasteners according to EC5 section 8, norwegian NA
  - "NODEMaple XML.gh": runs calculations saved as NODEMaple XML files
- Enable canvas to check connection to Maple
- In case of non-functionality check that Maple has valid license

# Usage
- After installation of the library, the desired Maple workbooks can be opened and run. Check also information on the opening pages of the specific workbooks.
- Introduction videos to NODEMaple
  - YouTube: https://www.youtube.com/@NODEMaple
  - PeerTube: https://peertube.wtf/c/nodemaple/videos

# Contributing
This software has been made public in the hope of that it might be useful for other structural designers, professionals as well as students.
Everyone interested is very Welcome to contribute to this project.
As this project is done on a private and non commercial basis, please be aware that questions, contributions or suggestions might not be answered immediately or at all.

- You may use any programming environment of your choice, but I found the useage of Visual Code Editor with the Maple language support very useful.
- For Maple programming support please visit https://www.mapleprimes.com/
- Contact information see https://github.com/Anthrazit68

# Acknowledgmenent
I would like to thank everyone who helped with this project.

- Harald Liven from Moelven Limtre AS for help on questions regarding examples from Limtreboka
- all the Maple gurus from https://www.mapleprimes.com/
- my daughter Astrid for general coding tips and GitHub support
- Grasshopper Python scripts were generated with the help of Proton Lumo
- Grasshopper canvas bitmaps were generated using Google Gemini

# License
Copyright (C) 2024  Andreas Zieritz

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
