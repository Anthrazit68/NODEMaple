# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# Create_NODENationalAnnex.mm : writes the national annex values of one library
#
# The values are kept in Data/Materialdata.xlsx, sheet "national annex": one row
# per value, sorted by Eurocode part and generation, two columns per annex
# (value and clause). CreateNationalAnnex takes the rows of the given Eurocode
# parts and writes them to the data file of the library.
#
# Included by build/Utils.mpl, build/Timber.mpl, build/Steel.mpl and
# build/Concrete.mpl. Build-time helper only - not part of any library.
#
#   eurocodes      : Eurocode parts of the library, e.g. ["EN 1995-1-1"]
#   required       : values the code needs, [Eurocode, parameter, applies to].
#                    The build stops if one is missing in the Norwegian column.
#   outputFilename : data file, path relative to the NODELibrary folder

CreateNationalAnnex := proc(eurocodes::list(string), required::list(list(string)), outputFilename::string)
	local rawData, dataTable, annexes, i, j, key, r, outputFile;

	rawData := NODEImportSheet("Data/Materialdata.xlsx", "national annex");

	if [seq(rawData[1, j], j = 1..4)] <> ["Eurocode", "Generation", "Parameter", "Applies to"] then
		error("sheet national annex: the first four columns must be Eurocode, Generation, Parameter, Applies to")
	end if;

	# annex columns: header "XX", followed by a column with the header "Clause (XX)"
	annexes := [];
	for j from 7 to LinearAlgebra:-ColumnDimension(rawData) - 1 do
		if type(rawData[1, j], 'string') and rawData[1, j + 1] = cat("Clause (", rawData[1, j], ")") then
			annexes := [op(annexes), j]
		end if;
	end do;

	dataTable := table();
	for i from 2 to LinearAlgebra:-RowDimension(rawData) do
		if member(rawData[i, 1], eurocodes) then
			for j in annexes do
				# empty cells are imported as 0: value not defined for this annex
				if type(rawData[i, j], 'numeric') and rawData[i, j] = 0 then
					next
				elif not (type(rawData[i, j], 'numeric') and rawData[i, j] > 0) then
					error("sheet national annex, row %1, %2: %3 is not a valid number", i, rawData[1, j], rawData[i, j])
				end if;
				key := rawData[i, 1], round(rawData[i, 2]), rawData[1, j], rawData[i, 3], rawData[i, 4];
				if assigned(dataTable[key]) then
					error("sheet national annex, row %1: %2 is defined twice", i, [key])
				end if;
				dataTable[key] := rawData[i, j];
			end do;
		end if;
	end do;

	for r in required do
		if not assigned(dataTable[r[1], 1, "NO", r[2], r[3]]) then
			error("sheet national annex: no Norwegian value for %1", r)
		end if;
	end do;

	outputFile := FileTools[Text][Open](outputFilename, create=true, overwrite=true);
	FileTools[Text][WriteString](outputFile, sprintf("dataTable := %s:\n", NODESortedString(eval(dataTable))));
	FileTools[Text][Close](outputFile);
end proc:

CreateNationalAnnex := NODEGuarded(eval(CreateNationalAnnex)):	# no saving after an error
