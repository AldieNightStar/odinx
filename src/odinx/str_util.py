HORIZONTAL_LINE = "~=~*"*10
HORIZONTAL_LINE_LONG = "~=~*"*20

ERR_NOSLASH = "Package should have at least one slash '/' and not start with 'http(s)://'"
ERR_WRONGNAME = "Package has wrong name. Make sure you specified it correctly. Example: AldieNightstar/packageName"

def strip_repo_package_name(package: str):
    if not "/" in package:
        raise Exception(ERR_NOSLASH)

    # Remove https// prefix
    if package.startswith("http://"):
        package = package[7:]
    elif package.startswith("https://"):
        package = package[8:]

    # Remove sites
    if not "/" in package:
        raise Exception(ERR_NOSLASH)

    # Remove site prefix before next "/"
    # For example left="github.com"  right="name/package"
    left, _, right = package.partition("/")
    if "." in left:
        package = right

    # Package still needs to have slash
    if not "/" in package:
        raise Exception(ERR_WRONGNAME)

    return package

def strip_ending_dots(text: str, size:int, dots="..."):
    if size < 3:
        return text
    if len(text) <= size:
        return text
    return text[0:size-len(dots)] + dots