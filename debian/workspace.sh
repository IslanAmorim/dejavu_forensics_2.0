# Sourced by /usr/bin/dejavu-forensics and /usr/bin/dejavu-forensics-gui.
# The program and its models stay read-only in /usr/share/dejavu-forensics;
# commands that write (new extensions, training, the GUI) work on a per-user
# tree, passed to the program in DEJAVU_HOME.
USERDIR="${XDG_DATA_HOME:-$HOME/.local/share}/dejavu-forensics"

workspace() {
    if [ ! -f "$USERDIR/extensoes.json" ]; then
        mkdir -p "$USERDIR/extensoes_novas"
        # Links are enough: the program writes a temporary file and renames
        # it over the link. Files already in the tree are never touched.
        # ponytail: a model added by a later version of the package reaches
        # an existing tree only after "rm -r ~/.local/share/dejavu-forensics";
        # adding the missing links on upgrade would lift that.
        cp -rs --update=none "$SYS/modelos" "$SYS/dados" \
            "$SYS/relatorios_extensoes" "$USERDIR/"
        # last: marks the tree as complete
        cp "$SYS/extensoes.json" "$USERDIR/extensoes.json"
    fi
    export DEJAVU_HOME="$USERDIR"
}

# base, treinar, cascata and podar overwrite models and features in place:
# they get real copies instead of links.
materialize() {
    find "$USERDIR" -type l | while IFS= read -r link; do
        cp --remove-destination "$(readlink -f "$link")" "$link"
    done
}
