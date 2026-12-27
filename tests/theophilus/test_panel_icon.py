"""The icon of a module's panel (theophilus.panel_icon): the shapes of an SVG
written anew, in lines of one width and with nothing else of the file; and
each file that is refused, whole."""

import pytest

from theophilus.panel_icon import MOST, icon_of

ROOT = 'xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"'
LINES = ('fill="none" stroke="#000" stroke-width="1.75" '
         'stroke-linecap="round" stroke-linejoin="round"')


def svg(shapes, root=ROOT):
    return f"<svg {root}>{shapes}</svg>".encode()


def made(shapes):
    return f"<svg {ROOT} {LINES}>{shapes}</svg>".encode()


@pytest.mark.parametrize("shape", [
    '<path d="M8 2v4"/>', '<path d="m9 16 2 2 4-4zM3,10.5H18.25 a.5-.5+1 0"/>',
    '<path d="MmZzLlHhVvCcSsQqTtAa0123456789+-., "/>',
    '<polyline points="4 17 10 11 4 5"/>',
    '<polygon points="12,2 22,8.5 -22,15.5 +12,.5"/>',
    '<circle r="10" cx="12" cy="12"/>', '<circle r="1"/>',
    '<ellipse rx="9" ry="3" cx="12" cy="5"/>', '<ellipse rx="9" ry="3"/>',
    '<line x1="12" y1="2" x2="12" y2="22"/>', '<line/>', '<line x1="-.5"/>',
    '<rect width="18" height="18" x="3" y="4" rx="2" ry="2"/>',
    '<rect width="+18.5" height="0.75"/>'])
def test_each_shape_is_given_with_its_own_numbers_and_forms(shape):
    assert icon_of(svg(shape)) == made(shape)


def test_the_shapes_keep_their_order_and_a_group_is_gone_from_round_them():
    shapes = ('<rect width="18" height="18"/>', '<path d="M8 2v4"/>',
              '<circle r="3"/>', '<path d="M3 10h18"/>')
    first, *others = shapes
    assert icon_of(svg(f"\n  {first}<g><g>\t{others[0]}</g>{others[1]}</g>"
                       f"<g/>{others[2]}\n")) == made("".join(shapes))


def test_what_goes_in_as_fill_colour_and_width_comes_out_as_the_one_line():
    given = svg(
        '<g fill="#fd0" opacity="0.2" id="a" class="b">'
        '<path fill="red" stroke="blue" stroke-width="9" d="M8 2v4" '
        'style="stroke:green" onclick="alert(1)" href="https://x.example" '
        'clip-path="url(#a)"/><circle cy="4" pathLength="3" r="2"/></g>',
        root=f'{ROOT} width="512" height="512" fill="red" stroke="#4a7" '
             f'stroke-width="3" onload="alert(1)"')
    assert icon_of(given) == made('<path d="M8 2v4"/>'
                                  '<circle r="2" cy="4"/>')


@pytest.mark.parametrize("round_it", [
    lambda whole: b"\xef\xbb\xbf" + whole,
    lambda whole: b'<?xml version="1.0" encoding="UTF-8"?>\n' + whole,
    lambda whole: b"<!-- by hand, \xc3\xa9 -->" + whole + b"\n<!-- so -->",
    lambda whole: whole.replace(b"svg", b"s:svg").replace(
        b"xmlns", b"xmlns:s").replace(b"<path", b"<s:path").replace(
        b"http://www.w3.org/2000/s:svg", b"http://www.w3.org/2000/svg")],
    ids=["a mark of its order", "a declaration", "words of the author's",
         "a prefix"])
def test_a_file_is_read_as_xml_has_it(round_it):
    assert icon_of(round_it(svg('<path d="M8 2v4"/>'))) == \
        made('<path d="M8 2v4"/>')


def test_what_comes_out_goes_in_again_unchanged():
    for shapes in ('<path fill="red" d="m9 16&#32;2 2\n4-4"/>', "<line/>",
                   '<g><rect ry="1" height="2" width="3"/></g>'):
        once = icon_of(svg(shapes))
        assert once is not None and icon_of(once) == once


SHAPE = '<path d="M8 2v4"/>'


@pytest.mark.parametrize("given", [
    svg(f"{SHAPE}<script>alert(1)</script>"),
    svg(f"{SHAPE}<style>path {{ fill: red }}</style>"),
    svg(f'<a href="https://x.example">{SHAPE}</a>'),
    svg(f'{SHAPE}<image href="https://x.example/a.png"/>'),
    svg(f'{SHAPE}<use href="#a"/>'), svg(f"<defs>{SHAPE}</defs>"),
    svg(f"{SHAPE}<foreignObject/>"), svg(f"{SHAPE}<text>Now</text>"),
    svg(f"{SHAPE}<title>Tides</title>"), svg(f"<svg {ROOT}>{SHAPE}</svg>"),
    svg(f'{SHAPE}<path xmlns="http://www.w3.org/1999/xhtml" d="M8 2"/>'),
    svg('<path d="M8 2v4"><title>Tides</title></path>'),
    svg(f'<path d="M8 2v4">{SHAPE}</path>'), svg(f"<Path d='M8 2v4'/>")],
    ids=["a script", "a style", "a link", "a picture", "another's shape",
         "a shape that is not drawn", "a page", "a text", "a title",
         "an svg within", "a path of another namespace",
         "a title within a shape", "a shape within a shape",
         "a name in another case"])
def test_a_file_with_any_other_element_is_refused(given):
    assert icon_of(given) is None


@pytest.mark.parametrize("given", [
    svg(f"{SHAPE}Tides"), svg(f"<g>Tides{SHAPE}</g>"),
    svg('<path d="M8 2v4">Tides</path>'), svg(f"{SHAPE}<![CDATA[Tides]]>"),
    svg(f"{SHAPE}\u00a0"), svg(f"{SHAPE}&amp;")], ids=repr)
def test_a_file_with_a_text_is_refused(given):
    assert icon_of(given) is None


@pytest.mark.parametrize("given", [
    b"<!DOCTYPE svg>" + svg(SHAPE),
    b'<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" '
    b'"http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">' + svg(SHAPE),
    b'<!DOCTYPE svg [<!ENTITY d "M8 2v4">]>' + svg('<path d="&d;"/>'),
    b'<!DOCTYPE svg [<!ENTITY a "' + b"M" * 99 + b'"><!ENTITY b "' +
    b"&a;" * 99 + b'"><!ENTITY c "' + b"&b;" * 99 + b'">]>' +
    svg('<path d="&c;"/>'), svg('<path d="&d;"/>')],
    ids=["one", "one of an address", "an entity", "entities of entities",
         "an entity of none"])
def test_a_file_with_a_document_type_is_refused_and_no_entity_is_expanded(
        given):
    assert icon_of(given) is None


@pytest.mark.parametrize("given", [
    svg(f'<g transform="scale(2)">{SHAPE}</g>'),
    svg('<path d="M8 2v4" transform="rotate(45)"/>'),
    svg(SHAPE, root=f'{ROOT} transform="scale(2)"')])
def test_a_file_with_a_transform_is_refused(given):
    assert icon_of(given) is None


@pytest.mark.parametrize("given", [
    svg(SHAPE, root='viewBox="0 0 24 24"'),
    svg(SHAPE, root='xmlns="http://www.w3.org/2000/SVG" viewBox="0 0 24 24"'),
    svg(SHAPE, root='xmlns="http://www.w3.org/2000/svg"'),
    svg(SHAPE, root=ROOT.replace("24 24", "512 512")),
    svg(SHAPE, root=ROOT.replace("0 0 24", "0 -1 24")),
    f"<g {ROOT}>{SHAPE}</g>".encode(), f"<path {ROOT} d='M8 2v4'/>".encode()],
    ids=["no namespace", "another", "no viewBox", "a larger one",
         "one that is moved", "a group", "a shape"])
def test_a_file_whose_root_is_another_is_refused(given):
    assert icon_of(given) is None


@pytest.mark.parametrize("given", [
    b"", b"{}", b"tides", b"<svg", svg(SHAPE)[:-1], svg(SHAPE) * 2,
    svg('<path d="M8 2v4">'), svg("<path d='M8 2v4' d='M8 2v4'/>"),
    svg(SHAPE).decode().encode("utf-16"), svg(f"{SHAPE}<!-- é -->").decode()
    .encode("latin-1"), svg(SHAPE) + b"\x00", svg("\x00")],
    ids=["nothing", "an object", "a word", "a beginning", "one cut short",
         "two", "one not closed", "a form twice", "UTF-16", "Latin-1",
         "a NUL after", "a NUL within"])
def test_what_is_no_xml_of_utf_8_is_refused(given):
    assert icon_of(given) is None


@pytest.mark.parametrize("shape", [
    "<path/>", '<path fill="red"/>', "<polyline/>", "<polygon/>",
    '<circle cx="1" cy="1"/>', '<ellipse rx="1"/>', '<ellipse ry="1"/>',
    '<rect width="1"/>', '<rect height="1"/>'])
def test_a_shape_without_what_it_needs_is_refused(shape):
    assert icon_of(svg(shape)) is None


@pytest.mark.parametrize("number", [
    "", " ", "NaN", "Infinity", "1e3", "1E3", "0x10", "1,5", "5.", ".", "-",
    "+-1", "1 2", " 1", "1px", "50%", "\u0661", "1_0", "&#10;1",
    "calc(1)", "url(#a)"])
def test_what_is_no_number_is_refused(number):
    for shape in (f'<circle r="{number}"/>', f'<line x1="{number}"/>',
                  f'<circle r="1" cx="{number}"/>',
                  f'<rect width="1" height="1" rx="{number}"/>',
                  f'<polygon points="1 2 {number}x 3"/>'):
        assert icon_of(svg(shape)) is None, shape


@pytest.mark.parametrize("points", ["", " ", ",", "1 2 3e1 4", "1 2;3 4",
                                    "NaN 1", "1 2&#10;3 4", "url(#a)"])
def test_points_that_are_no_numbers_are_refused(points):
    assert icon_of(svg(f'<polyline points="{points}"/>')) is None


@pytest.mark.parametrize("form", [
    "", "8 2v4", " M8 2", "L8 2", "M8 2 url(#a)", "M1e3 2", "M8 2;v4",
    "MNaN 2", "M8 2&#10;v4", "M8 2&#9;v4", "M\u0668 2", "M8 2&quot;",
    "M8 2 &lt;script>", "path('M8 2')", "none"])
def test_a_form_that_is_none_of_a_path_is_refused(form):
    assert icon_of(svg(f'<path d="{form}"/>')) is None


def test_a_file_of_more_than_its_most_is_refused_whatever_it_holds():
    assert MOST == 8192
    room = MOST - len(svg(SHAPE))
    assert icon_of(svg(SHAPE + " " * room)) == made(SHAPE)
    assert icon_of(svg(SHAPE + " " * (room + 1))) is None


def test_a_file_that_draws_nothing_is_refused():
    assert icon_of(svg("")) is None
    assert icon_of(svg("<g><g/></g>")) is None
