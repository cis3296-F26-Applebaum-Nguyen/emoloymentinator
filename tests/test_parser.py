import logging
from dotenv import load_dotenv

from src.core.job_review import review_posting
from src.core.models import JobPosting

load_dotenv()
logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)

from src.core.query_parser import parse_search_request, SearchParseError

queries = [
    "remote python developer jobs in Florida posted this week",
    "entry level software engineer in Philadelphia, PA",
    "part time data analyst, at least $25/hour",
    "internship cloud engineer within 30 miles of Philadelphia",
    "jobs on the Main Line outside Philadelphia",   # triggers the area resolver (a second AI call)
    "what's the weather in Miami?",                  # should be rejected
    "asdfgh",                                        # junk input
]

# test the parsing against the ai
for q in queries:
    print("\n>>", q)
    try:
        print(parse_search_request(q))
    except SearchParseError as e:
        print("SearchParseError:", e)


# test our reviewer function
job = JobPosting(title="Junior Backend Developer", company="Acme",
                 location="Philadelphia, PA",
                 description="1-2 years Python and Django. PostgreSQL a plus. Cover letter required.")
print(review_posting(job))