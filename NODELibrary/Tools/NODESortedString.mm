# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# NODESortedString.mm : deterministic text form of a Maple value, used by the
# Create_*.mm scripts when they write the Data_*.mm files.
#
# Why: sprintf("%a", T) prints table entries (and set elements) in Maple's
# internal order, which changes from session to session. Every build then
# rewrote all Data_*.mm files with the same values in a different order, so
# Git showed changes where there were none. NODESortedString prints tables and
# sets with their entries sorted by their own text form, so the same data
# always gives the same file. Reading the text back gives the same value.
#
# Included by build/Utils.mpl, build/Timber.mpl, build/Steel.mpl and build/Concrete.mpl before
# the Create scripts run. Build-time helper only - not part of any library.

NODESortedString := proc(x)
	local idx, parts;

	if type(x, 'table') then
		parts := [seq(
			cat("(", StringTools:-Join(map(e -> sprintf("%a", e), idx), ", "), ")=", NODESortedString(x[op(idx)])),
			idx in [indices(x)])];
		return cat("table([", StringTools:-Join(sort(parts, 'lexorder'), ","), "])")

	elif type(x, 'set') then
		parts := map(NODESortedString, [op(x)]);
		return cat("{", StringTools:-Join(sort(parts, 'lexorder'), ", "), "}")

	elif type(x, 'list') then
		return cat("[", StringTools:-Join(map(NODESortedString, x), ", "), "]")

	else
		return sprintf("%a", x)
	end if
end proc:
