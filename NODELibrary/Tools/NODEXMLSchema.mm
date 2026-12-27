# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2026 Andreas Zieritz
#
# NODEXMLSchema.mm : compares an XML file with NODEMaple.xsd
# Source: NODEMaple.xsd (read when the library is built, see Create_NODEXMLSchema.mm)

NODEXMLSchema := module()
	description "Compares an XML file with NODEMaple.xsd";
	option package;
	export Deviations;
	local simple, complex, CheckElement;

$include "Tools/Data_NODEXMLSchema.mm"

	Deviations := proc(xmltree)::list(string);
		description "List of texts, one for each place where the file does not match the schema";
		local root;
		root := xmltree;
		if not XMLTools:-IsElement(root) then		# document: header, comments and the database element
			root := op(select(XMLTools:-IsElement, [op(root)]))
		end if;
		if XMLTools:-ElementName(root) <> "database" then
			return [cat("the file starts with ", XMLTools:-ElementName(root), " instead of database")]
		end if;
		return CheckElement(root, "/database")
	end proc:


	CheckElement := proc(x, typename::string)::list(string);
		description "Attributes and child elements of one element";
		uses XMLTools;
		local found, place, attributes, elements, a, name, value, rule, children, n, y;

		found := [];
		place := ElementName(x);
		if HasAttribute(x, "name") then
			place := cat(place, " ", AttributeValue(x, "name"))
		end if;
		attributes := rhs(complex[typename][1]);
		elements := rhs(complex[typename][2]);

		for name in ListTools:-Flatten([AttributeNames(x)]) do
			value := AttributeValue(x, name);
			a := select(r -> r[1] = name, attributes);
			if a = {} then
				found := [op(found), cat(place, ": ", name, " is unknown")]
			elif a[1][2] <> "xs:string" then
				rule := simple[a[1][2]];
				if (rule[1] = "values" and not member(value, rule[2]))
					or (rule[1] = "pattern" and not StringTools:-RegMatch(rule[2], value)) then
					found := [op(found), cat(place, ": ", name, " = \"", value, "\" is not valid (", a[1][2], ")")]
				end if;
			end if;
		end do;
		for a in attributes do
			if a[3] and not HasAttribute(x, a[1]) then
				found := [op(found), cat(place, ": ", a[1], " is missing")]
			end if
		end do;

		children := select(IsElement, ContentModel(x));
		for a in elements do
			n := nops(select(y -> ElementName(y) = a[1], children));
			if n < a[3] then
				found := [op(found), cat(place, ": ", a[1], " is missing")]
			elif a[4] <> -1 and n > a[4] then
				found := [op(found), cat(place, ": ", a[1], " is there ", n, " times")]
			end if;
		end do;
		for y in children do
			a := select(r -> r[1] = ElementName(y), elements);
			if a = {} then
				found := [op(found), cat(place, ": ", ElementName(y), " is unknown")]
			else
				found := [op(found), op(CheckElement(y, a[1][2]))]
			end if;
		end do;

		return found
	end proc:

end module:
