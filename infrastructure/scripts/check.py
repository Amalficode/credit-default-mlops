"""Non-billable checks. Run in a local copy with Terraform installed."""
import os
import pathlib
import subprocess
import sys
import shutil
import tempfile

root = pathlib.Path(__file__).resolve().parents[1]
env = dict(os.environ, CHECKPOINT_DISABLE="1", TF_IN_AUTOMATION="1", TF_INPUT="0")
for name in list(env):
    if name.startswith(("YC_", "AWS_", "TF_VAR_", "TF_CLI_ARGS", "TF_DATA_DIR", "TF_WORKSPACE")):
        del env[name]
tf = os.environ.get("CHECK_TERRAFORM") or shutil.which("terraform")
if not tf:
    raise SystemExit("Install Terraform 1.12.2 or run the supplied Colab notebook.")


def run(folder, *args):
    print("\n$ terraform", *args, flush=True)
    subprocess.run([tf, *args], cwd=folder, env=env, check=True)


def check():
    # Copy only declarative inputs into a clean directory, without backend metadata.
    with tempfile.TemporaryDirectory() as tmp:
        dst = pathlib.Path(tmp) / "infrastructure"
        for f in root.rglob("*"):
            rel = f.relative_to(root)
            if ".terraform" in rel.parts or not f.is_file():
                continue
            if f.suffix not in (".tf", ".hcl", ".tfvars") or ".auto.tfvars" in f.name:
                continue
            target = dst / rel
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(f, target)
        run(dst,"fmt","-recursive","-check","-diff")
        layout = dst / "modules/layout"
        run(layout,"init","-backend=false","-no-color")
        run(layout,"validate","-no-color")
        run(layout,"test","-no-color")
        for d in (dst / "bootstrap", dst):
            run(d,"init","-backend=false","-lockfile=readonly","-no-color")
            run(d,"validate","-no-color")
        run(dst,"test","-no-color")
        print("PASS: configuration validated, 5 layout tests + 3 mock plans. No deployment.")


if __name__ == "__main__":
    try:
        check()
    except subprocess.CalledProcessError as err:
        sys.exit(err.returncode)
