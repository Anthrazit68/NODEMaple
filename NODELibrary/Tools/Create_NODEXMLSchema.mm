# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# Create_NODEXMLSchema.mm : writes the rules of NODEMaple.xsd as a data file
#
# Maple cannot check a file against a schema (XMLTools:-Validate ignores the
# schema), so the build translates NODEMaple.xsd for NODEXMLSchema.mm. The
# schema stays the only place where the rules are written.
#
# Only the parts of XSD that NODEMaple.xsd uses are translated; anything else
# stops the build. xs:key, xs:keyref and xs:unique are skipped (only checked by
# Check-XML.ps1), and so is the order of the elements.
#
# Included by build/Utils.mpl. Build-time helper only - not part of any library.
#
#   simple[type]  = ["values", {allowed}] or ["pattern", regular expression]
#   complex[type] = ["attributes" = {[name, type, required]},
#                    "elements" = {[name, type, minOccurs, maxOccurs]}]  (maxOccurs -1 = no limit)

CreateXMLSchema := proc(xsdFilename::string, outputFilename::string)
	local simple, complex, root, tag, att, kids, readSimple, readComplex, readElement, x, r, outputFile;
	uses XMLTools;

	tag := x -> ElementName(x);
	att := (x, name, default) -> `if`(HasAttribute(x, name), AttributeValue(x, name), default);
	# child elements without comments and text
	kids := x -> remove(y -> ElementName(y) = "xs:annotation", select(IsElement, ContentModel(x)));

	simple := table(); complex := table();

	readSimple := proc(x)
		local restriction, facets, values;
		restriction := kids(x);
		if nops(restriction) <> 1 or tag(restriction[1]) <> "xs:restriction" then
			error("%1: simpleType %2 must have one xs:restriction", xsdFilename, att(x, "name", "?"))
		end if;
		facets := kids(restriction[1]);
		if {op(map(tag, facets))} = {"xs:enumeration"} then
			values := {op(map(y -> AttributeValue(y, "value"), facets))};
			simple[AttributeValue(x, "name")] := ["values", values]
		elif map(tag, facets) = ["xs:pattern"] then
			simple[AttributeValue(x, "name")] := ["pattern",
				cat("^(", StringTools:-SubstituteAll(AttributeValue(facets[1], "value"), "\\d", "[0-9]"), ")$")]
		else
			error("%1: simpleType %2 can only have enumerations or one pattern", xsdFilename, att(x, "name", "?"))
		end if;
	end proc;

	# returns the name of the type; an element with its own complexType gets the path as type name
	readElement := proc(x, path)
		local inner;
		if HasAttribute(x, "type") then
			return AttributeValue(x, "type")
		end if;
		inner := select(y -> tag(y) = "xs:complexType", kids(x));
		if nops(inner) <> 1 then
			error("%1: element %2 has no type", xsdFilename, AttributeValue(x, "name"))
		end if;
		readComplex(inner[1], cat(path, "/", AttributeValue(x, "name")));
		return cat(path, "/", AttributeValue(x, "name"))
	end proc;

	readComplex := proc(x, name)
		local y, z, attributes, elements, m;
		attributes := {}; elements := {};
		for y in kids(x) do
			if tag(y) = "xs:attribute" then
				attributes := attributes union {[AttributeValue(y, "name"), AttributeValue(y, "type"), evalb(att(y, "use", "") = "required")]}
			elif member(tag(y), {"xs:all", "xs:sequence"}) then
				for z in kids(y) do
					if tag(z) <> "xs:element" then
						error("%1: %2 in %3 is not supported", xsdFilename, tag(z), name)
					end if;
					m := att(z, "maxOccurs", "1");
					elements := elements union {[AttributeValue(z, "name"), readElement(z, name), parse(att(z, "minOccurs", "1")), `if`(m = "unbounded", -1, parse(m))]}
				end do
			else
				error("%1: %2 in %3 is not supported", xsdFilename, tag(y), name)
			end if;
		end do;
		complex[name] := ["attributes" = attributes, "elements" = elements];
	end proc;

	root := CleanXML(ParseFile(xsdFilename));
	if not IsElement(root) then		# document: header, comments and the schema element
		root := op(select(IsElement, [op(root)]))
	end if;

	for x in kids(root) do
		if tag(x) = "xs:simpleType" then
			readSimple(x)
		elif tag(x) = "xs:complexType" then
			readComplex(x, AttributeValue(x, "name"))
		elif tag(x) = "xs:element" then
			readElement(x, "")		# "/database"
		else
			error("%1: %2 is not supported", xsdFilename, tag(x))
		end if;
	end do;

	# every type that is used must exist
	for x in [entries(complex, 'nolist')] do
		for r in rhs(x[1]) do
			if r[2] <> "xs:string" and not assigned(simple[r[2]]) then
				error("%1: type %2 of attribute %3 is not defined", xsdFilename, r[2], r[1])
			end if
		end do;
		for r in rhs(x[2]) do
			if not assigned(complex[r[2]]) then
				error("%1: type %2 of element %3 is not defined", xsdFilename, r[2], r[1])
			end if
		end do;
	end do;
	if not assigned(complex["/database"]) then
		error("%1: element database is missing", xsdFilename)
	end if;

	outputFile := FileTools[Text][Open](outputFilename, create=true, overwrite=true);
	FileTools[Text][WriteString](outputFile, sprintf("simple := %s:\ncomplex := %s:\n", NODESortedString(eval(simple)), NODESortedString(eval(complex))));
	FileTools[Text][Close](outputFile);
end proc:

CreateXMLSchema := NODEGuarded(eval(CreateXMLSchema)):	# no saving after an error
