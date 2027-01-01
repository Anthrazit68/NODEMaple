# NODECollectSheets.mm : collect the rows of several source sheets of an Excel file (backlog #38)
# Copyright (C) 2026  Andreas Zieritz

# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# any later version.

# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.

# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

# Build tools, not part of a library.

# Sheet names of an Excel file. ExcelTools:-WorkbookData only works in the Maple window.
# The script sends the list twice; if the copies differ, the text was damaged on the way.
NODESheetNames := proc(filename::string)
	local attempt, r, s, n;
	for attempt to 3 do
		r := ssystem(cat("powershell.exe -NoProfile -ExecutionPolicy Bypass -File build/Get-SheetNames.ps1 -Path \"", filename, "\""));
		s := StringTools:-Trim(r[2]);
		n := length(s)/2;
		if r[1] = 0 and type(n, posint) and n > 2 and s[1 .. n] = s[n+1 .. -1] and s[n-1 .. n] = "//" then
			return StringTools:-Split(s[1 .. n-2], "/")
		end if;
		printf("  NOTE: %s, sheet names could not be read, new attempt\n", filename);
		Threads:-Sleep(1);
	end do;
	error "%1: sheet names not readable: %2", filename, r[2]
end proc:

# NODECollectSheets: naming rules of the source sheets:
#   sheet  : <Type>_<name>, e.g. Screw_ESSVE; sheets without a listed type are ignored
#   row 1  : headers. Columns are found by their header, the order is free.
#            A header in parentheses, e.g. (def), and a column without a header are notes,
#            unless the import asks for them by name, e.g. (Source).
#            Any other unknown header, a header used twice or a missing required one stops the build.
#   Skip   : optional column; a row with any text there is not used
#   Type   : optional column; must be the type of the sheet name
# A row without a value in the first text column is empty and not used.
#
# columns : list of [header, "text" | "number", required true | false, value of an empty cell]
# sheetnameastype : true = the first value of a row is the name after the underscore instead of the type
# Returns a list of rows [type, value of column 1, value of column 2, ...]
NODECollectSheets := proc(filename::string, types::list(string), columns::list, sheetnameastype := false)
	local sheets, sheet, typ, pos, raw, nr, nc, heads, colno, j, h, i, c, k, v, row, rows, names, n0, isempty;

	isempty := v -> evalb(v = NULL or v = "" or (type(v, string) and StringTools:-Trim(v) = "") or type(v, undefined));
	names := map2(op, 1, columns);
	rows := table();
	n0 := 0;

	sheets := NODESheetNames(filename);

	for sheet in sheets do
		pos := StringTools:-FirstFromLeft("_", sheet);
		if pos = 0 then next end if;
		typ := sheet[1 .. pos-1];
		if not member(typ, types) then next end if;

		raw := NODEImportSheet(filename, sheet);
		nr, nc := LinearAlgebra:-Dimension(raw);
		colno := table();
		for j to nc do
			h := raw[1, j];
			if isempty(h) or h = 0 or h = 0. then next end if;
			h := StringTools:-Trim(convert(h, string));
			if h[1] = "(" and h[-1] = ")" and not member(h, names) then next end if;
			if not member(h, [op(names), "Skip", "Type"]) then
				error "%1, sheet %2: unknown header %3 (write a note column in parentheses)", filename, sheet, h
			elif assigned(colno[h]) then
				error "%1, sheet %2: header %3 is used twice", filename, sheet, h
			end if;
			colno[h] := j;
		end do;
		for c in columns do
			if c[3] and not assigned(colno[c[1]]) then
				error "%1, sheet %2: header %3 is missing", filename, sheet, c[1]
			end if;
		end do;

		k := 0;
		for i from 2 to nr do
			v := raw[i, colno[names[1]]];
			if isempty(v) or v = 0 or v = 0. then next end if;
			if assigned(colno["Skip"]) then
				v := raw[i, colno["Skip"]];
				if not (isempty(v) or v = 0 or v = 0.) then next end if;
			end if;
			if assigned(colno["Type"]) and raw[i, colno["Type"]] <> typ then
				error "%1, sheet %2, row %3: type %4 does not match the sheet name", filename, sheet, i, raw[i, colno["Type"]]
			end if;
			row := [`if`(sheetnameastype, sheet[pos+1 .. -1], typ)];
			for c in columns do
				v := `if`(assigned(colno[c[1]]), raw[i, colno[c[1]]], "");
				if isempty(v) then
					v := c[4]
				elif c[2] = "number" and not type(v, numeric) then
					error "%1, sheet %2, row %3: %4 is not a number: %5", filename, sheet, i, c[1], v
				end if;
				row := [op(row), v];
			end do;
			n0 := n0 + 1;
			k := k + 1;
			rows[n0] := row;
		end do;
		printf("  %-28s %5d rows\n", sheet, k);
	end do;

	if n0 = 0 then
		error "%1: no sheet with a name like %2_... has rows", filename, types[1]
	end if;
	return [seq(rows[i], i = 1 .. n0)];
end proc:
