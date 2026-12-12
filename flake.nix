{
  description = "Hoff: a minimal, offline TODO and quick-note app (Textual TUI)";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAllSystems (pkgs: rec {
        hoff = pkgs.python3Packages.buildPythonApplication {
          pname = "hoff-tui";
          version = "1.0.0";
          pyproject = true;
          src = ./tui;
          build-system = [ pkgs.python3Packages.setuptools ];
          dependencies = [ pkgs.python3Packages.textual ];
          pythonImportsCheck = [ "hoff_tui" ];

          meta = {
            description = "Minimal, offline TODO and quick-note app for the terminal";
            license = pkgs.lib.licenses.gpl3Plus;
            mainProgram = "hoff";
          };
        };

        default = hoff;
      });

      apps = forAllSystems (pkgs: {
        default = {
          type = "app";
          program = "${self.packages.${pkgs.stdenv.hostPlatform.system}.hoff}/bin/hoff";
        };
      });

      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          packages = [
            (pkgs.python3.withPackages (p: [ p.textual p.textual-dev ]))
          ];

          shellHook = ''
            export PYTHONPATH="$PWD/tui''${PYTHONPATH:+:$PYTHONPATH}"
          '';
        };
      });
    };
}
