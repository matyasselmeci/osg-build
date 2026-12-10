# osg-build

## Requirements

The following RPM package names apply to RHEL-compatible 8, 9, and 10
systems. The shared requirements support the package preparation and source
handling used by `osg-build` tasks.

| Software | RPM package | Used for |
| --- | --- | --- |
| Python 3 | `python3` | Running `osg-build` and its tools. |
| Git | `git-core` | Accessing Git-backed package sources. |
| RPM build tools (`rpmbuild`) | `rpm-build` | Base requirement; creates source RPMs for `prebuild`, `prepare`, `rpmbuild`, `lint`, `mock`, and `koji`, and runs `rpmbuild -bp` for `prepare`. |
| Subversion client | `subversion` | Accessing legacy Subversion-backed package sources (optional). |
| EPEL RPM macros | `epel-rpm-macros` | Processing package specs that use EPEL macros; provided by EPEL. |
| GPG | `gnupg2` | Package signing with `osg-promote` |

Install these additional packages for the corresponding tasks:

| Task or feature | Software | RPM package |
| --- | --- | --- |
| `lint` | rpmlint | `rpmlint` |
| `quilt` | Quilt | `quilt` |
| `mock` | Mock (version 2.1 or later) | `mock` |
| `koji`, Koji tools, or Mock configurations fetched from Koji | Koji client (version 1.33.0 or later) | `koji` |
| `koji` and Koji tools | OpenSSL | `openssl` |
| `koji` and Koji tools | Kerberos workstation utilities | `krb5-workstation` |

