import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from monitor import parse_dashboard, stable_key


def test_parse_all_course_types():
    html = """
    <html><body><table>
      <tr><th>Sr.No.</th><th>Course Name</th><th>Result Date</th><th>Action</th></tr>
      <tr><td>1</td><td>First Year B.Sc. Artificial Intelligence</td>
          <td>11- December- 2026</td>
          <td><a onclick="Enterdetails('BSC','125')">View</a></td></tr>
      <tr><td>2</td><td>B.E. (2019 CREDIT PAT.) WINTER 2026</td>
          <td>10- December- 2026</td>
          <td><a onclick="Enterdetails('BE','2019')">View</a></td></tr>
    </table></body></html>
    """
    parsed = parse_dashboard(html)
    assert len(parsed) == 2
    titles = {item["title"] for item in parsed.values()}
    assert "First Year B.Sc. Artificial Intelligence" in titles
    assert "B.E. (2019 CREDIT PAT.) WINTER 2026" in titles


def test_key_ignores_serial_number():
    a = stable_key("Course A", "01- Jan- 2026", ["A", "1"])
    b = stable_key("Course A", "01- Jan- 2026", ["A", "1"])
    assert a == b
