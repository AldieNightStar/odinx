# Odinx - Build System
```
Usage:
    odinx init               - Create odin project in this folder
    
    odinx build src          - Build the src in project
    odinx build all          - Build all src_* in project
    odinx release src        - Build the src in project as release
    odinx release all        - Release all src_* in project
    odinx run src            - Run the project

    odinx object src         - Build object files
    odinx shared src         - Build shared library

    odinx ols                - Generate ols.json (Odin Language Server json)
    odinx ols src            - Generate ols.json with specific target from specific src
    odinx target             - List of targets
    odinx target src [name]  - Change target for the src in project
```

# `odinproject.json`
```json
{
    "name": "myproject",
    "collections": {},
    "args": [],
    "targets": {
        "src": "linux_amd64",
        "src_js": "js_wasm32"
    },
    "scripts": {
        "hello": "echo Hello world!"
    }
}
```

# Installation
* Install `python`
* Install `uv`. Check their site how to do that
* Add `bin/odinx` to your PATH
    * On windows you should have `git-bash`

# Create project
```bash
mkdir myproject
cd myproject
odinx init
```

# Build project
```bash
# Build all src_* folders with their platforms
odinx build all
odinx release all

# Build specific src_* folder
odinx build src_js
odinx release src_js

# Run the application
odinx run src

# Create release object files
odinx object src

# Create release shared library
odinx shared src
```

# Scripts
```json
{
    // ...
    "scripts": {
        "echo": "echo",
        "generate_code": "python mygenerator",
        "web_server": "npx serve build"
    }
}
```
* Then run as `odinx [script]` command
```bash
odinx echo Hello!
odinx generate_code argument1 argument2 ...
odinx web_server
```

# OLS profiles
* This build system allows to switch profiles between sources `src_*`
* Helps to develop for different platforms wihtout chaning profiles by hand
* Just use this command:
```bash
odinx ols src_js
odinx ols src
```
* It will change profile according to the folder platform (Provided by `odinproject.json`)