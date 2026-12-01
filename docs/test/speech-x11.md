# Speech and X11 acceptance

| Case | Required observation |
| --- | --- |
| SXT01 | Exact candidate index and collection hashes match three original package rows and actual file records. Descriptor versions/assets match the installed and fixed publisher sources. Apply every vendor patch without fuzz, retaining the real logs. |
| SXT02 | The actual product speech function emits nonzero signed 16-bit mono PCM at its documented 8 kHz output. Speech text goes through standard input and fixed arguments. Record actual native loaded-object paths and matching file hashes. |
| SXT03 | Three declared speech inputs produce byte-identical PCM with and without the forwarding observer. Verify observer initialization and reject symbol-lookup failure. Observe and resolve each native connection, including a failed Pulse socket; do not assert that speech makes no connections. |
| SXT04 | The same observer records a real `XOpenDisplay` call, a successful loopback TCP connection and actual X setup bytes. The controlled peer closes after setup; it does not manufacture an XKB reply or establish a vulnerability exploit. |
| SXT05 | Repeat speech with a declared loopback display and record the actual outcome. Treat it as a changed-profile control, not the supported default. Preserve all observed connections and PCM. |
| SXT06 | On the actual running candidate app, bind image reference, healthy state, speech source, loaded-file hashes, selected environment, mount destinations, devices, network and privilege settings. Require the same container/image and health after the probe. A separate component fixture does not pass this case. |
| SXT07 | A proposed limitation identifies exact supported callers and excluded configuration changes, retains scanner rows and has a recorded review decision. Alternatively, a repair passes before/after affected-input controls, interfaces, speech/SIP and the applicable authentication/recovery/source checks. |
| SXT08 | Final candidate/source/profile/report hashes match all required results. No native, physical, audibility or general libX11 safety claim transfers from these tests. |
| SXT09 | An incomplete inventory and an inventory with an incorrect measured digest fail the actual probe. Missing, zero or malformed SHA-256 values remain explicit input failures. The actual release collector requests all-file metadata and its output matches independently measured executable/library bytes. |
| SXT10 | Reproduce the compiler's denied write into a Linux directory owned by another UID with all capabilities dropped. Compile in private temporary storage and return the actual ELF through stdout without adding capabilities or a writable host mount. The original hosted workflow must subsequently pass. |

Compile the test-only observer with `cc -shared -fPIC -Wall -Wextra -Werror -O2 tests/speech_x11/observe.c -ldl -o observe.so` in an isolated compatible Linux tool environment. The [probe](../../tests/speech_x11/probe.py) consumes an exact candidate-derived file inventory and the observer path. Runtime libraries and the product's three-second speech bound remain unchanged. Do not install the observer in a released image.

The release collector explicitly requests Syft `file.metadata.selection=all` and SHA-1/SHA-256 measurements. Package file claims with an absent digest or a zero placeholder cannot replace measured native file hashes. `python -m unittest discover -s tests -p test_speech_inventory.py` checks the refusal categories; real producer/probe controls remain required.

SXT01 passed its recorded source checks. SXT02 through SXT05 passed in the component fixture with matching files described in the [status](../status/speech-x11.md). SXT06 through SXT08 remain open. Compilation or an empty observer log cannot replace them.
