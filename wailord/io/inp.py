# -*- coding: utf-8 -*-
"""Multi-job ORCA harness generator (wailord batch shell).

Single-run ORCA inputs: use **pychum** (``pychum.render_orca``, TOML +
dataclasses). This module builds multi-basis / multi-spin directory trees and
SLURM harnesses from a YAML experiment config.

XYZ coordinate text for ``* xyz`` blocks comes from ``wailord.io.xyz``
(chemparseplot for structured parse; plain text helpers for embedding).

.. _ORCA input description:
   https://sites.google.com/site/orcainputlibrary/generalinput
"""
import wailord.io as waio
import wailord._utils as wau
from wailord.io.spin import configured_state, directory_name

import os
import shlex
import textwrap
import warnings
import itertools as itertt
from pathlib import Path
from operator import itemgetter

import yaml

SCAN_TYPES = {"D": "Dihedral", "B": "Bond", "A": "Angle"}
CONSTRAINT_TYPES = {"D": "Dihedral", "B": "Bond", "A": "Angle", "C": "Cartesian"}
AXIS_PROXY = {"x": 1, "y": 2, "z": 3}  # 0 is the atom type


class inpGenerator:
    """Multi-job ORCA harness generator (batch shell).

    Single-run ORCA inputs belong in **pychum** (``pychum.render_orca``).
    This class builds multi-basis / multi-spin directory trees and harness
    scripts from a YAML experiment config — that is the wailord batch role.
    """

    def __init__(self, filename):
        self.qc = None
        self.xyz = []
        self.xyzpath = None
        self.spin = None
        self.extra = None
        self.conf_path = Path(filename)
        self.geomlines = None
        self.xyzlines = []
        self.prjname = "wailordFold"
        self.scf = None
        self.viz = None
        self.paramlines = None
        self.keylines = None
        self.blocks = None
        self.config = None
        self.scripts = []
        self.output_root = None

        fpath = Path(filename)
        with fpath.open(mode="r") as ymlfile:
            self.config = wau.DotDict(yaml.safe_load(ymlfile))

    def __repr__(self):
        return f"{self.config}"

    def _root(self) -> Path:
        if self.output_root is None:
            self.output_root = Path.cwd().resolve()
        return self.output_root

    def read_yml(self):
        """Returns the overall output."""
        self.qc, self.xyzpath, self.spin = itemgetter("qc", "xyz", "spin")(self.config)
        # Test later
        if "basis_sets" not in self.qc:
            self.qc["basis_sets"] = ["semi_emp"]
        # Test this later, with and without, also try overrides
        if "extra" in self.config:
            self.extra = self.config["extra"]
        else:
            print("Consider using None in the yml file for extra")

    def parse_geom(self, geom):
        """Rework the geometry into output"""
        textlines = []
        textlines.append("\n%geom")
        if "scan" in geom:
            textlines.append(f"\n  Scan\n")
            for scanthing in geom.scan.keys():
                if scanthing.capitalize() in SCAN_TYPES.values():
                    textlines.append(
                        self.geom_scan(geom.scan[f"{scanthing}"], scantype=scanthing)
                    )
                else:
                    raise TypeError(
                        f"Only dihedral, bond and angle scan types are supported, got {scanthing} instead"
                    )
            textlines.append(f"  end")
        if "constrain" in geom:
            textlines.append(f"\n  Constraints\n")
            for consthing in geom.constrain.keys():
                if consthing.capitalize() in CONSTRAINT_TYPES.values():
                    textlines.append(
                        self.geom_constrain(
                            geom.constrain[f"{consthing}"], constype=consthing
                        )
                    )
                else:
                    raise TypeError(
                        f"Only dihedral, bond, angle, and cartesian constraints are supported, got {consthing} instead"
                    )
            textlines.append(f"  end")
        if "maxiter" in geom:
            string = f"""
            maxiter {geom.maxiter}
            """
            textlines.append(textwrap.dedent(string))
        textlines.append("\nend\n")
        return "".join(textlines)

    def geom_constrain(self, cons, constype):
        """Handles constraints"""
        linesthing = []
        constype = constype[0][0].upper()
        for constraint in cons:
            btwn = constraint["between"]
            if "value" in constraint.keys():
                value = float(constraint["value"])
            else:
                value = ""
            if constype != "C":
                btwn_num = btwn.split(" ")
                # TODO Handle the other types as tuples (B,2)
                comment = self.scan_comment(
                    btwn,
                    thistype=constype,
                    use_types=CONSTRAINT_TYPES,
                    usage="constraint on",
                )
                # if constype == 'B' and len(btwn_num) == 2:
            else:
                warnings.warn(
                    f"Cartesian comments have not been implemented", UserWarning
                )
                comment = ""
            linesthing.append(f"    {{ {constype} {btwn} {value} C }} # {comment}\n")
        return "".join(linesthing)

    def geom_scan(self, thing, scantype):
        """Handles scans"""
        linesthing = []
        scantype = scantype[0][0].upper()
        for thingline in thing:
            btwn, fromto, points = itemgetter(
                "between",
                "range",
                "points",
            )(thingline)
            comment = self.scan_comment(btwn, scantype)
            linesthing.append(
                f"    {scantype} {btwn} = {fromto[0]}, {fromto[1]}, {points} # {comment}\n"
            )
        return "".join(linesthing)

    def scan_comment(self, between, thistype, use_types=SCAN_TYPES, usage="scan for"):
        """Generate a comment line, or raise an error"""
        outtmp = []
        tmp = list(map(int, between.split()))
        thiskey = use_types[f"{thistype}"]
        if not self.xyz:
            raise SyntaxError("No XYZ file is loaded for atom comments")
        symbols = waio.xyz.atom_symbols(self.xyz[-1])
        for i in tmp:
            if i < 0 or i >= len(symbols):
                raise SyntaxError(
                    "Trying to use an atom which does not exist, check indices"
                )
            outtmp.append(f"{symbols[i]}{i}")
        gencom = "--".join(outtmp)
        return f"{thiskey} {usage} {gencom}"

    def parse_xyz(self):
        """Generate folder structure for each system"""
        self.xyzpath = Path(self.xyzpath)
        if not self.xyzpath.is_dir():
            xyz_path = self.conf_path.parent / self.config.xyz
            self.xyz.append(xyz_path)
            self.xyzlines.append(waio.xyz.coord_block(xyz_path))
            # Geometry
            if "geom" in self.config:
                self.geomlines = self.parse_geom(self.config.geom)
            # Paramter Blocks
            if "params" in self.config:
                self.paramlines = self.parse_params(self.config.params)
            if "scf" in self.config:
                self.scf = self.parse_scf(self.config.scf)
            if "viz" in self.config:
                self.viz = self.parse_viz(self.config.viz)
            if "keywords" in self.config:
                self.keylines = self.parse_keywords(self.config.keywords)
            if "blocks" in self.config:
                self.blocks = self.parse_blocks(self.config.blocks)
            self.gendir_qc(extra=None)
        else:
            for root, dirs, files in os.walk(self.xyzpath.resolve()):
                for filename in files:
                    if Path(filename).suffix == ".xyz":
                        xyz_path = self.conf_path.parent / f"{root}/{filename}"
                        self.xyz.append(xyz_path)
                        self.xyzlines.append(waio.xyz.coord_block(xyz_path))
                        # Geometry
                        if "geom" in self.config.keys():
                            self.geomlines = self.parse_geom(self.config.geom)
                            # Paramter Blocks
                        if "params" in self.config.keys():
                            self.paramlines = self.parse_params(self.config.params)
                        if "scf" in self.config.keys():
                            self.scf = self.parse_scf(self.config.scf)
                        if "viz" in self.config.keys():
                            self.viz = self.parse_viz(self.config.viz)
                        if "keywords" in self.config.keys():
                            self.keylines = self.parse_keywords(self.config.keywords)
                        if "blocks" in self.config.keys():
                            self.blocks = self.parse_blocks(self.config.blocks)
                        self.gendir_qc(extra=None)
        pass

    def parse_blocks(self, blocks):
        """Render the configured blocks as a single ORCA input string.

        The following YAML sets a tolerance and a grid for three atoms.

        .. code-block:: yaml

           blocks:
             - method:
                 - Z_Tol: "1e-14"
                 - SpecialGridAtoms: "28, 29, 27"
                 - SpecialGridIntacc: "8, 8, 8"

        The entries retain their order in the output.

        .. code-block:: text

           %method
             Z_Tol 1e-14
             SpecialGridAtoms 28, 29, 27
             SpecialGridIntacc 8, 8, 8
           end

        Args:
            blocks: A sequence of mappings from block names to keyword lists.

        Returns:
            A string with one section per block.
        """
        blines = []
        for bname in blocks:
            for bid, bdat in bname.items():
                blines.append(f"\n%{bid}\n")
                for line in bdat:
                    for key, value in line.items():
                        string = f"  {key} {value}\n"
                        blines.append(string)
                blines.append("end\n")
        return "".join(blines)

    def parse_keywords(self, keywords):
        keylines = []
        for kl in keywords:
            keylines.append(f"\n! {kl}")
        return "".join(keylines)

    def parse_yml(self):
        """Handle the various options"""
        self.output_root = Path.cwd().resolve()
        if self.spin is None:
            # Deal with parsing the basic structure
            self.read_yml()
        self.parse_xyz()
        if self.qc.active is True:
            self.parse_qc()
        pass

    def parse_viz(self, viz):
        if viz.chemcraft is True:
            string = """

            %output
            Print[ P_Basis ] 2
            Print[ P_MOs ] 1
            end

            """
            return textwrap.dedent(string)

    def parse_scf(self, scf):
        textlines = []
        textlines.append("\n%scf\n")
        if "brokensym" in scf:
            textlines.append(
                f"  BrokenSym {scf.brokensym.more_unpaired}, {scf.brokensym.less_unpaired}"
            )
        if "maxiter" in scf:
            string = f"""
            maxiter {scf.maxiter}
            """
            textlines.append(textwrap.dedent(string))
        textlines.append("\nend\n")
        return "".join(textlines)

    def parse_params(self, params):
        """Rework the parameters into output. Recall that these do not require
        relaxation, and can also take fixed variables. On the other hand, these
        need more information to set up."""
        textlines = []
        textlines.append("%paras\n")
        for param in params:
            if param.get("value"):
                param["slot"]["name"] = param["name"]
                self.xyzlines[-1], comment = self.params_slot(param["slot"])
                textlines.append(self.params_value(param, comment))
            elif param.get("range"):
                param["slot"]["name"] = param["name"]
                self.xyzlines[-1], comment = self.params_slot(param["slot"])
                textlines.append(self.params_range(param, comment))
            else:
                raise TypeError(
                    f"Currently only value and range variables are supported"
                )
        textlines.append("end\n")
        return "".join(textlines)

    def params_slot(self, thing):
        if not "xyz" in thing or thing["xyz"] is not True:
            raise TypeError("Currently only supports xyz")
        atype, anum, axis, name = itemgetter("atype", "anum", "axis", "name")(thing)
        xyztmp = self.xyzlines[-1].split("\n")
        if anum < 0 or anum >= len(xyztmp):
            raise TypeError(f"atom index {anum} is outside the coordinate block")
        aline = xyztmp[anum].split()
        if not aline or aline[0] != atype:
            found = aline[0] if aline else "blank line"
            raise TypeError(f"Expected {atype} at index {anum}, found {found}")
        if axis not in AXIS_PROXY:
            raise TypeError(f"axis must be one of x, y, z, got {axis}")
        aline[AXIS_PROXY[axis]] = f"{{{name}}}".ljust(15, " ")
        xyztmp[anum] = "    ".join(aline)
        # print("\n".join(xyztmp))
        xyzblock = "\n".join(xyztmp)
        comment = f"# {axis}-axis of {atype}{anum}"
        return xyzblock, comment

    def params_value(self, thing, comment):
        name, val = itemgetter("name", "value")(thing)
        return f"\t{name} = {val} {comment}\n"

    def params_range(self, thing, comment):
        """Handles variables with range"""
        name, lrange, points = itemgetter("name", "range", "points")(thing)
        return f"\t{name} = {lrange[0]}, {lrange[1]}, {points} {comment}\n"

    def genharness(self, basename, slow=False):
        """
        Generate a harness file.

        Args:
            basename (str): The folder into which the harness should be put.
            slow (bool): A parameter used to ensure better practices, rate limits to submitting 10 files every 30 seconds
        Returns:
            Nothing: This generates a file, and nothing else
        """
        harness_rel = Path(os.path.normpath(Path(basename).parent.parent / "harness.sh"))
        dest = wau.ensure_output_file(self._root(), harness_rel)
        with wau.open_text_nofollow(dest, "w") as op:
            op.write("#!/usr/bin/env bash\n")
            op.write('cur_file=$(realpath "$0")\n')
            op.write('export cur_dir=$(dirname "${cur_file}")\n')

            # Define the job command based on the availability of qsub
            op.write("if command -v qsub &> /dev/null; then\n")
            op.write("    job_command=\"qsub\"\n")
            op.write("else\n")
            op.write("    echo \"qsub not found, using bash instead.\"\n")
            op.write("    job_command=\"bash\"\n")
            op.write("fi\n")
            op.write("\n")
            for num, script in enumerate(self.scripts, start=1):
                rel = Path(script)
                folder = rel.parent.as_posix()
                cd_target = "./" if folder == "." else "./" + folder
                op.write(f"cd {shlex.quote(cd_target)}\n")
                op.write(f"${{job_command}} {shlex.quote('./' + rel.name)}\n")
                op.write('cd "$cur_dir"\n')
                op.write("\n")
                if slow is True and num % 10 == 0:
                    op.write('echo "Slowing down!"\n')
                    op.write("sleep 30s\n")
                    op.write("\n")

    def parse_qc(self):
        qcList = list(
            itertt.chain(self.qc.style, self.qc.calculations, self.qc.basis_sets)
        )
        self.qcopts = qcList
        pass

    def gendir_qc(self, basename=None, extra=None):
        """Function to generate QC folder structure recursively"""
        if basename is None:
            xyz_path = Path(self.xyz[-1])
            slug = f"{waio.xyz.system_label(xyz_path)}_{xyz_path.stem}"
            wau.safe_segment(slug, "system slug")
            basename = wau.safe_relative(str(self.prjname), "project name") / slug
        if extra is not None:
            print("Overwriting extra from yml file")
            self.extra = extra
        for styl in self.config.qc.style:
            wau.safe_segment(str(styl), "qc style")
            styl = styl.replace(" ", "_")
            wau.safe_segment(styl, "qc style")
            self.gendir_qcspin(basename / styl)
        self.genharness(basename)
        pass

    def spin_dirs(self):
        """Maps the spin folders to the configured (charge, multiplicity)"""
        dirs = {}
        for sp in self.spin:
            wau.safe_segment(str(sp), "spin")
            state = configured_state(sp)
            spin_dir = directory_name(*state)
            if dirs.setdefault(spin_dir, state) != state:
                raise ValueError(
                    f"spins {dirs[spin_dir]} and {state} share the folder "
                    f"{spin_dir}; use one experiment for each"
                )
        return dirs

    def gendir_qcspin(self, path):
        """Generates the spin folders"""
        for spin_dir in self.spin_dirs():
            wau.safe_segment(spin_dir, "spin")
            self.gendir_qccalc(path / spin_dir)
        pass

    def gendir_qccalc(self, path):
        """Generates set of calculation folders"""
        for cal in self.config.qc.calculations:
            wau.safe_segment(str(cal), "calculation")
            self.gendir_qcbasis(path / cal)
        pass

    def gendir_qcbasis(self, path):
        """Generates the directory of input files. Note that the folders will have +
        replaced by P and * by 8"""
        for base in self.config.qc.basis_sets:
            wau.safe_segment(str(base), "basis set")
            bas = base.replace("+", "P").replace("*", "8")
            wau.safe_segment(bas, "basis set")
            out = path / bas
            wau.ensure_output_dir(self._root(), out)
            self.geninp(out, basis=str(base))
        pass

    def geninp(self, path, basis=None):
        """Write the input with the configured basis, charge and multiplicity.

        The directory spelling encodes plus and star as P and 8. The
        corresponding characters in a name such as def2-SVP are literal.
        """
        parts = Path(path).parts
        if basis is None:
            basis = parts[-1].replace("P", "+").replace("8", "*")
        charge, mult = self.spin_dirs()[parts[-3]]
        tmpconf = {
            # Reverse the function call order
            "basis": basis,
            "calc": parts[-2],
            "spin": f"{charge} {mult}",
            "style": parts[-4].replace("_", " "),
            "name": path / "orca.inp",
            "unrestricted": False,
        }
        if self.scf is not None:
            if tmpconf["style"].find("UKS") != -1 or tmpconf["style"].find("UHF") != -1:
                tmpconf["unrestricted"] = True
        self.writeinp(tmpconf)
        self.putscript(
            to_loc=path,
            from_loc=self.conf_path.parent / self.config.jobscript,
            slug=f"{tmpconf['basis']}_{tmpconf['style']}",
        )
        pass

    def putscript(self, from_loc, to_loc, slug):
        """Copies the jobscript"""
        job_name = wau.safe_segment(str(self.config.jobscript), "jobscript")
        rel_script = Path(to_loc) / job_name
        scriptname = wau.ensure_output_file(self._root(), rel_script)
        wau.write_bytes_nofollow(scriptname, Path(from_loc).read_bytes())
        slug = wau.safe_segment(slug.replace(" ", "_"), "job name")
        rep_obj = {
            "prev": ["ORCA_CALCULATION"],
            "to": [slug],
        }
        wau.repkey(scriptname, rep_obj)
        if self.viz is not None:
            if self.config.viz.chemcraft is True:
                with wau.open_text_nofollow(scriptname, "a") as script:
                    string = """
                    cd $SLURM_SUBMIT_DIR
                    $orcadir/orca_2mkl orca -molden"""
                    script.writelines(textwrap.dedent(string))
        self.scripts.append(rel_script)
        pass

    def writeinp(self, confobj, extralines=None):
        """Writes an input file. Minimally should have:
        basis, calc, spin, style, name
        extralines: Optional set of lines to write out before the coordinate block
        """
        if extralines is None:
            extralines = self.extra
        basis, calc, spin, style, name, unrestricted = itemgetter(
            "basis", "calc", "spin", "style", "name", "unrestricted"
        )(confobj)
        if basis == "semi_emp":
            basis = ""
        for field, text in (
            ("style", style),
            ("basis", basis),
            ("calculation", calc),
        ):
            if not isinstance(text, str) or "\n" in text or "\r" in text or "\x00" in text:
                raise ValueError(f"unsafe {field} for ORCA input")
        dest = wau.ensure_output_file(self._root(), Path(name))
        with wau.open_text_nofollow(dest, "w") as op:
            op.write(f"!{style} {basis} {calc}\n")
            if self.keylines is not None:
                op.writelines(self.keylines)
                op.write("\n")
            if extralines is not None:
                op.writelines(extralines)
                op.write("\n")
            if unrestricted is True:
                op.writelines(self.scf)
                op.write("\n")
            if self.viz is not None:
                op.writelines(self.viz)
            if self.paramlines is not None:
                op.writelines(self.paramlines)
            if self.blocks is not None:
                op.writelines(self.blocks)
            if self.geomlines is not None:
                op.writelines(self.geomlines)
                op.write("\n")
            op.write(f"\n*xyz {spin}")
            op.write("\n")
            op.write(self.xyzlines[-1])
            op.write("*")
        pass


class simpleInput:
    """Base class for representing the simple input line"""

    def __init__(self, data):
        self.contents = None
        return

    def __repr__(self):
        return f"!{self.contents}"


class blockInput:
    """Base class representing block inputs"""

    def __init__(self, data):
        self.keyword = None
        self.lines = None
        return

    def __repr__(self):
        string = f"""
        %block {self.keyword}
            {self.lines}
        end
        """
        return textwrap.dedent(string)


class coordBlock:
    """Base class for the coordinate block"""

    def __init__(self, data):
        self.keyword = None
        self.lines = None
        return

    def __repr__(self):
        string = f"""
        *block {self.keyword}
            {self.lines}
        *
        """
        return textwrap.dedent(string)
