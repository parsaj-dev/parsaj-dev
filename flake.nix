{
  description = "Parsa Jafari: an ice core of my public code";

  # nix eval --raw github:parsaj-dev/parsaj-dev#core
  # It only reads a text file. Nothing is built and nothing is run.
  outputs = _: { core = builtins.readFile ./core/core.ansi; };
}
