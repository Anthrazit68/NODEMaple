# NODEImportSheet.mm : safe reading of the Excel files in the build (backlog #41)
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
# Build tool, not part of a library. Include it before the Create_*.mm files.
#
# After an error Maple continues with the next statement of a build file. The library
# would then be saved with the data of an earlier build. Therefore:
#   NODEImportSheet : reads a sheet, with a new attempt if the file cannot be read
#   NODEGuarded     : wraps a data procedure; after an error in it nothing more is saved,
#                     because `target` is no longer a valid workbook. Set `target` again
#                     before the next build.

NODEImportSheet := proc(filename::string, sheet::string)
	local attempt, attempts;
	attempts := 3;
	for attempt to attempts do
		try
			return convert(ExcelTools:-Import(filename, sheet, _rest), Matrix)
		catch:
			if attempt = attempts then
				error "%1, sheet %2 could not be read (%3 attempts). Is the file open in Excel? %4",
					filename, sheet, attempts, StringTools:-FormatMessage(lastexception[2 .. -1])
			end if;
			printf("  NOTE: %s, sheet %s could not be read, new attempt\n", filename, sheet);
			Threads:-Sleep(1);
		end try;
	end do;
end proc:

NODEGuarded := proc(p::procedure)
	proc()
		global target;
		try
			p(args)
		catch:
			target := "BUILD STOPPED - nothing more is saved, see the first error above/";
			error
		end try
	end proc
end proc:
