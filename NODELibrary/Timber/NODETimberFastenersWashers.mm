# NODETimberFastenersWashers.mm : timber fasteners, washer properties and mechanical checks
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

NODETimberFastenersWashers := module()
    description "Data API and Eurocode 5 Clause 8.5.2(3) capacity evaluation for connection washers";
    option package;

    # Public API entry bounds exposed to external spreadsheets or calculation blocks
    export fasteners, producers, producer_products, detailinformation, dbolt, dint, dext, s, 
           A_ef, N_axk, N_axk_area, screws, f_headk, source, producersFor, productsFor;

    # Encapsulated module-level configurations - zero global context pollution
    local metadata, fm_dbolt, prod, bet, descr, fm_dint, fm_dext, fm_s, fm_screws, fm_fhead, fm_source;

# $include MUST sit at the absolute start of the file line (column 1) to build correctly
$include "Timber/Data_NODETimberFastenersWashers.mm"

    # Safely evaluate and bind dynamic properties into public handles
    fasteners         := "Skive";
    producers         := eval(prod);
    producer_products := eval(bet);
    detailinformation := eval(descr);
    dbolt             := eval(fm_dbolt);
    dint              := eval(fm_dint);
    dext              := eval(fm_dext);
    s                 := eval(fm_s);
    screws            := eval(fm_screws);     # screw products a washer fits, {} = washer for bolts
    f_headk           := eval(fm_fhead);
    source            := eval(fm_source);     # text (backlog #53)

    # Eurocode 5 EN 1995-1-1: Clause 8.5.2(3) effective area checking procedure
    A_ef := proc(dia, prodName::string, typ::string)
        local A_, dext_, dint_, s_, rawDia, key;
        uses Units[Simple];

        rawDia := convert(dia, 'unit_free');
        key    := rawDia, prodName, typ;

        if assigned(dint[key]) and assigned(dext[key]) and assigned(s[key]) then
            # Extract first members safely from configuration datasets
            dint_ := op([dint[key]])[1];
            dext_ := op([dext[key]])[1];
            s_    := op([s[key]])[1];

            # Apply EN 1995-1-1 8.5.2(3) maximum limit check: dext_eff = min(dext, 12s, 4d)
            dext_ := evalf(min(dext_, 12 * s_, 4 * rawDia * Unit('mm')));
            
            # Area calculation: A_ef = (dext_eff^2 - dint^2) * Pi / 4
            A_ := evalf((dext_^2 - dint_^2) * Pi / 4);
            return A_;
        else
            error "NODETimberFastenersWashers:-A_ef: undefined dimensions for parameters %1, %2, %3", dia, prodName, typ;
        end if;
    end proc:

    # Washer producers for a type of fastener ("Bolt" or "Screw") and diameter, sorted, [] if there are none
    producersFor := proc(chosenFastener::string, dia)
        local d_, p;
        d_ := convert(dia, 'unit_free');
        if not assigned(prod[d_]) then
            return []
        end if;
        return sort([seq(`if`(productsFor(chosenFastener, dia, p) = [], NULL, p), p in prod[d_])], 'lexorder')
    end proc:

    # Washers of a producer. A washer made for certain screws (e.g. HUS) is no washer for a bolt.
    productsFor := proc(chosenFastener::string, dia, prodName::string)
        local d_, w;
        d_ := convert(dia, 'unit_free');
        if not assigned(bet[d_, prodName]) then
            return []
        end if;
        return sort([seq(`if`(evalb(chosenFastener = "Screw") = evalb(fm_screws[d_, prodName, w] <> {}), w, NULL), w in bet[d_, prodName])], 'lexorder')
    end proc:

    # EN 1995-1-1, 8.5.2(2): 3 f_c,90,k on the contact area, with f_c,90,k = 2.5 N/mm2.
    # The value is adjusted to the timber in washerCapacity (EC5_83.mm)
    N_axk_area := proc(dia, prodName::string, typ::string)
        uses Units[Simple];
        return convert(evalf(7.5 * Unit('N/mm^2') * A_ef(dia, prodName, typ)), 'units', 'kN');
    end proc:

    # Characteristic axial capacity: washers for screws with the head pull-through parameter of the ETA
    # (EN 1995-1-1, 8.7.2, rho_k = 350 kg/m3), other washers with the contact area
    N_axk := proc(dia, prodName::string, typ::string)
        local key;
        uses Units[Simple];
        key := convert(dia, 'unit_free'), prodName, typ;
        if assigned(fm_screws[key]) and fm_screws[key] <> {} then
            return convert(evalf(fm_fhead[key] * op(fm_dext[key])^2), 'units', 'kN')
        else
            return N_axk_area(dia, prodName, typ)
        end if;
    end proc:

end module: