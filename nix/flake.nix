{
  description = "Mist benchmarks on x86_64 Linux";
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    rust-overlay = {
      url = "github:oxalica/rust-overlay";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };
  outputs =
    { nixpkgs, rust-overlay, ... }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs {
        inherit system;
        overlays = [ (import rust-overlay) ];
        config.allowUnfreePredicate =
          pkg:
          builtins.elem (nixpkgs.lib.getName pkg) [
            "cccl"
            "cuda_cccl"
            "cuda_compat"
            "cuda_crt"
            "cuda_cudart"
            "cuda_nvcc"
            "libnvptxcompiler"
            "libnvvm"
          ];
      };
      cuda = pkgs.cudaPackages_13_2;
      # vLLM ships CUDA 13.0. Use the glibc-compatible headers from nixpkgs.
      wheelCuda = pkgs.cudaPackages_13_0;
      # Upstream wheels and the Basalt release use standard Linux loader paths.
      # Run all three engines with the same filesystem layout and host driver.
      runtime = pkgs.buildFHSEnv {
        name = "bench-runtime";
        targetPkgs = p: [
          p.python312
          p.stdenv.cc.cc.lib
          p.zlib
          p.libGL
          p.glib
          p.numactl
          p.libffi
          p.openssl
          p.gcc15
          p.gnumake
          p.which
          p.git
          p.curl
          p.uv
          p.bash
        ];
        runScript = pkgs.writeShellScript "run-benchmark" ''
          export NVCC_PREPEND_FLAGS="-I${wheelCuda.cuda_cudart}/include -I${pkgs.lib.getOutput "include" wheelCuda.cuda_crt}/include"
          export NVCC_CCBIN="${pkgs.gcc15}/bin/g++"
          export LD_LIBRARY_PATH="/run/opengl-driver/lib:$LD_LIBRARY_PATH"
          exec "$@"
        '';
      };
    in
    {
      devShells.${system}.default = pkgs.mkShell {
        packages = [
          pkgs.rust-bin.stable."1.100.0".minimal
          cuda.cuda_nvcc
          cuda.cuda_cudart
          pkgs.pkg-config
          pkgs.cmake
          pkgs.python312
          pkgs.nodejs_24
          pkgs.gnumake
          pkgs.uv
          pkgs.git
          pkgs.curl
          pkgs.ruff
          pkgs.shellcheck
          pkgs.nixfmt
          pkgs.huggingface-cli
          runtime
        ];
        CUDA_PATH = "${cuda.cuda_cudart}";
        NVCC_PREPEND_FLAGS = "-I${cuda.cuda_cudart}/include -I${pkgs.lib.getOutput "include" cuda.cuda_crt}/include";
        UV_PYTHON = "${pkgs.python312}/bin/python3.12";
        UV_PYTHON_DOWNLOADS = "never";
      };
    };
}
