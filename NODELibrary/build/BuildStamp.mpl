# Build stamp - included at the end of every build/<Lib>.mpl.
# Expects `buildlib` (library name, e.g. "Utils") and `target` (the workbook).
# Saves the table NODEBuildInfo_<Lib> into the workbook:
#   "built"  : build time (as written by Date())
#   "maple"  : Maple version that built the library, e.g. "Maple 2027.0"
#   "commit" : Git commit of the sources, "+ uncommitted changes" when the
#              NODELibrary folder had changes (workbooks excluded)
# NODEBridge:-Session prints it (REC|env|library|...), so every Grasshopper
# calculation shows which library build it ran on.
# The current directory is the NODELibrary folder (workbook Build sheet and
# build.ps1), so git runs there.

NODEBuildStamp := proc(lib::string)
	local info, r, d, dir;
	info := table();
	info["built"] := convert(Date(), string);
	info["maple"] := StringTools:-Split(kernelopts(version), ",")[1];
	dir := currentdir();
	try
		r := ssystem(cat("git -C \"", dir, "\" rev-parse --short HEAD"));
	catch:
		r := [1, ""];
	end try;
	if r[1] = 0 then
		info["commit"] := StringTools:-Trim(r[2]);
		try
			d := ssystem(cat("git -C \"", dir, "\" status --porcelain -- . \":(exclude)*.maple\""));
		catch:
			d := [1, ""];
		end try;
		if d[1] = 0 and StringTools:-Trim(d[2]) <> "" then
			info["commit"] := cat(info["commit"], " + uncommitted changes");
		end if;
	else
		info["commit"] := "unknown (git not available)";
	end if;
	return eval(info);
end proc:

assign(cat('NODEBuildInfo_', buildlib), NODEBuildStamp(buildlib)):
savelib(cat('NODEBuildInfo_', buildlib), target):
