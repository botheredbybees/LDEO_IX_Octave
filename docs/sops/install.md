# SOP: Install the package and build the image

## Who does this

Whoever sets up the processing machine. You need to be able to use the `docker` command on it and to install Python packages for your own user. You do not need to know how LDEO_IX works.

## When

Once per machine, before anyone processes a cast. Repeat the build (step 10) only when the repository changes.

Time: about 15 minutes of your attention, plus the first image build, which downloads the Octave base image and some Python libraries. The first build on a clean machine was not timed for this page; expect several minutes and a few gigabytes of download. The finished image takes about 9.7 GB on disk (`docker image inspect` reported 9,740,066,364 bytes). A rebuild with every layer already cached took 2 seconds.

## What done looks like

`ldeo-ix version` prints two lines, the second one naming the image:

```
ldeo-ix-octave 0.1.0.dev0
image ldeo-ix-octave:ix15 sha256:8f1907d8ceab upstream ecfda32 series ix15
```

The image id (`8f1907d8ceab` here) will be different on your machine. The package version may be later than the one shown.

## Before you start

- A Linux or macOS computer. Windows works only through WSL2 (Windows Subsystem for Linux, which gives Windows a Linux command line); the steps below must then be run inside the WSL2 Linux shell. This procedure was followed on Linux only; macOS and WSL2 were not tried.
- Docker installed, and your user allowed to run it. **Docker** runs programs in containers: a container is a sealed, ready-made Linux environment. Here it holds Octave and LDEO_IX, so you do not install either on your machine.
- Python 3.10 or newer, and `git`.
- About 15 GB of free disk space (the image is 9.7 GB; the rest is working room: a processed cast adds about 1.2 GB, most of it checkpoints).
- Internet access for steps 6, 8 and 10. After the image is built, processing needs none.
- A folder where you keep the repository, for example `~/software`.

## Steps

1. Check that Docker is installed.

   ```bash
   docker --version
   ```

   Expect one line like:

   ```
   Docker version 29.10.1, build c48360f
   ```

2. Check that Docker answers for your user, not only for the administrator. This is the same question `ldeo-ix` asks.

   ```bash
   docker version --format '{{.Server.Version}}'
   ```

   Expect a version number and nothing else:

   ```
   29.10.1
   ```

   If it prints an error instead, go to "If something goes wrong" before you continue.

3. Check Python.

   ```bash
   python3 --version
   ```

   Expect 3.10 or newer:

   ```
   Python 3.12.3
   ```

4. Check git.

   ```bash
   git --version
   ```

   Expect a version line such as `git version 2.43.0`.

5. Go to the folder where you keep the repository.

   ```bash
   cd ~/software
   ```

   No output.

6. Copy the repository to your machine (this is called cloning). Needs internet.

   ```bash
   git clone https://github.com/botheredbybees/LDEO_IX_Octave.git
   ```

   Expect `Cloning into 'LDEO_IX_Octave'...` and, when it ends, no error. It takes a few seconds.

7. Go into the clone. Every later step is run from here: `ldeo-ix build` needs the Dockerfile and the `ldeo_ix/` folder that are in the clone, and they are not part of the installed package.

   ```bash
   cd LDEO_IX_Octave
   ```

   No output.

8. Create a virtual environment (a private folder of Python packages, so the install does not touch the system Python), switch it on, and install the package into it. This is one line of three commands; they cannot be separated, because the second only works in the shell where the first was done.

   ```bash
   python3 -m venv .venv && . .venv/bin/activate && pip install .
   ```

   The last line of the output reads:

   ```
   Successfully installed PyYAML-6.0.4 ldeo-ix-octave-0.1.0.dev0
   ```

   (The PyYAML version may differ.) It takes about 5 seconds. Your prompt now starts with `(.venv)`. **Each time you open a new terminal, switch the environment on again with `. .venv/bin/activate` from this folder** before you use `ldeo-ix`.

9. Check that the command exists. At this point the image does not exist yet, and the output says so.

   ```bash
   ldeo-ix version
   ```

   On a machine that has no image yet, expect:

   ```
   ldeo-ix-octave 0.1.0.dev0
   image ldeo-ix-octave:ix15: not found (build it with 'ldeo-ix build', or fetch it with 'ldeo-ix pull')
   ```

10. Build the image. Needs internet, and the clone as the current folder. It prints Docker's own build log, many lines numbered `#1`, `#2` and so on, and takes several minutes the first time.

    ```bash
    ldeo-ix build
    ```

    A good build ends with these four lines (the long hash will differ) and returns to the prompt with no error:

    ```
    #21 exporting manifest list sha256:d4ef88a3d74f225d9c598ab1b3b91ad05b931567dee3487974f156456fb21cbf 0.0s done
    #21 naming to docker.io/library/ldeo-ix-octave:ix15 done
    #21 unpacking to docker.io/library/ldeo-ix-octave:ix15 done
    #21 DONE 0.1s
    ```

    The text `naming to docker.io/library/ldeo-ix-octave:ix15 done` is the line that matters.

11. Check the command again. Now it finds the image.

    ```bash
    ldeo-ix version
    ```

    Expect:

    ```
    ldeo-ix-octave 0.1.0.dev0
    image ldeo-ix-octave:ix15 sha256:d4ef88a3d74f upstream ecfda32 series ix15
    ```

    `upstream ecfda32` is the LDEO_IX version the image was built from. The `sha256:` value is the image id; every rebuild gives a new one, even when nothing changed. Write the upstream and series values down in your own notes: they go into every cast's record.

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `docker: the 'docker' command was not found; install Docker` (from `ldeo-ix version`; `ldeo-ix build` prints it after `error: `) | Docker is not installed, or not on your `PATH`. Install Docker for your system, open a new terminal, and repeat from step 1. |
| `docker: Docker is installed but not answering: permission denied while trying to connect to the docker API at unix:///var/run/docker.sock` (`ldeo-ix build` prints the same text after `error: `) | Your user may not use Docker. On Linux, ask an administrator to add you to the `docker` group (`sudo usermod -aG docker $USER`), then log out and in again, and repeat step 2. |
| `docker: Docker is installed but not answering: failed to connect to the docker API at unix:///var/run/docker.sock; check if the path is correct and if the daemon is running: ...` | The Docker service is not running. Start it (on Linux, `sudo systemctl start docker`; on macOS or WSL2, start Docker Desktop) and repeat step 2. The text after "answering:" is Docker's own last line, so yours may differ. |
| `error: ldeo-ix build needs the repository clone (the folder with the Dockerfile and ldeo_ix/): run it from the clone, or pass --context PATH` | You are not in the clone. `cd` to the `LDEO_IX_Octave` folder (step 7) and run the build again. |
| `ldeo-ix: command not found` | The virtual environment is not switched on in this terminal. From the clone, run `. .venv/bin/activate`. |
| The build stops with a Docker error about a download, a name that cannot be resolved, or a timeout (Docker's own text; not provoked on the test machine), and the command returns without the `naming to ... done` line | The build has to download the base image and some libraries and had no internet. Reconnect, and run `ldeo-ix build` again: finished layers are kept, so it continues instead of starting over. Docker's own message is shown; this package adds none. |
| The build stops with Docker's `no space left on device` (Docker's wording; not provoked on the test machine) | The disk is full. Free about 15 GB (`docker system df` shows how much Docker itself holds, and `docker image prune` removes unused images; read what it will remove before you agree), then run `ldeo-ix build` again. |
| `ldeo-ix version` shows `image ldeo-ix-octave:ix15: not found (build it with 'ldeo-ix build', or fetch it with 'ldeo-ix pull')` after step 10 | The build did not finish, or you built under another tag. Run step 10 again and read its last lines. |
| On Windows: no `docker` command inside WSL2 | Turn on WSL integration for your Linux distribution in Docker Desktop's settings, open a new WSL2 terminal, and repeat step 1. This was not tried for this page. |

## Related

- [README](../../README.md): what this package is, and what it is not.
- [Prepare your data](prepare-your-data.md): the next procedure.
- [Quickstart](../quickstart.md): the public example, step by step.
