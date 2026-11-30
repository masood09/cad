# Cad dev shell — build123d (OCCT B-rep kernel) + the Check Gate toolchain.
#
# Why this looks different from the other repo shells: build123d's kernel (OCP) ships
# only as PyPI manylinux wheels, and nixos-26.05 has no build123d / CadQuery / OCP at all
# (pythonocc-core is a different binding: OCC.Core.*, which build123d cannot import).
# The Python set therefore comes from PyPI via uv + uv.lock, and this shell supplies only
# the platform pieces those wheels need. See docs/adr/0001.
{
  inputs = {
    # Same channel as usul, so the shell's Python matches the machine's: python3 is
    # 3.13.18 on nixos-26.05, and cadquery-ocp-novtk publishes cp313 wheels.
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";
  };

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};

      python = pkgs.python3;

      # LD_LIBRARY_PATH for the manylinux_2_28 wheels. auditwheel vendors most of OCCT
      # inside the wheel, but the loader still wants the platform C/C++ runtime, zlib,
      # expat and X11/OpenGL present. libGL + libX11 are only needed if an interactive
      # viewer is ever added (ADR-0004 keeps them out of the headless loop).
      nativeLibs = with pkgs; [
        stdenv.cc.cc.lib
        zlib
        expat
        libGL
        libX11
        libXrender
      ];
    in
    {
      devShells.${system}.default = pkgs.mkShell {
        name = "cad";

        packages = [
          python
          pkgs.uv # resolver/installer; the venv lives in .venv/, driven by uv.lock
          pkgs.librsvg # rsvg-convert: SVG -> PNG for the Named View renders
          pkgs.just # the gate commands the Model is required to run
          pkgs.jq # reading report.json from a terminal or a script
          pkgs.ruff # lint: `just lint`, run by CI and the pre-commit hook
          pkgs.git
        ];

        # The wheels are not Nix derivations, so Nix cannot fix their RPATHs: the
        # loader needs to be told where the platform libraries are.
        LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath nativeLibs;

        # Keep uv off the network and off its own Python downloads inside the shell:
        # Python is provided by Nix, the dependency set by uv.lock.
        UV_PYTHON_DOWNLOADS = "never";

        shellHook = ''
          echo "cad shell: $(python --version), uv $(uv --version)"
          echo "gate: just check <slug> | check-all | print-file <slug> | new <slug>"
        '';
      };
    };
}
