HORIZONTAL_LINE = "~=~*"*10
HORIZONTAL_LINE_LONG = "~=~*"*20

ERR_NOSLASH = "Package should have at least one slash '/' and not start with 'http(s)://'"
def strip_ending_dots(text: str, size:int, dots="..."):
    if size < 3:
        return text
    if len(text) <= size:
        return text
    return text[0:size-len(dots)] + dots

def remove_prefix_indexed(text: str, substr: str):
    if substr not in text:
        return text
    start = text.index(substr)+len(substr)
    return text[start:]