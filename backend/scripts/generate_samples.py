"""Generate synthetic-but-realistic Indian resumes for demo seeding (deterministic)."""
import random

random.seed(42)

SKILL_SETS = {
    "react": ["React", "JavaScript", "TypeScript", "Node.js", "Redux", "HTML", "CSS", "REST APIs", "Git"],
    "java": ["Java", "Spring Boot", "Hibernate", "SQL", "Microservices", "REST APIs", "Docker", "Git"],
    "python": ["Python", "Django", "Flask", "SQL", "Pandas", "REST APIs", "Docker", "Git"],
    "qa": ["Selenium", "Java", "TestNG", "JIRA", "API Testing", "Postman", "SQL", "Git"],
    "devops": ["AWS", "Docker", "Kubernetes", "Terraform", "CI/CD", "Jenkins", "Linux", "Python"],
    "data": ["Python", "SQL", "Pandas", "Machine Learning", "TensorFlow", "Power BI", "NumPy", "Git"],
    "us_healthcare": ["US Healthcare", "HIPAA", "Claims Processing", "SQL", "Excel", "Medicare", "Medicaid", "Power BI"],
    "fullstack": ["React", "Node.js", "TypeScript", "MongoDB", "PostgreSQL", "GraphQL", "AWS", "Git"],
}

TITLES = {
    "react": "Frontend Engineer",
    "java": "Java Backend Engineer",
    "python": "Python Developer",
    "qa": "QA Automation Engineer",
    "devops": "DevOps Engineer",
    "data": "Data Scientist",
    "us_healthcare": "Healthcare Business Analyst",
    "fullstack": "Full Stack Engineer",
}

LOCATIONS = ["Gurgaon, Delhi NCR", "Noida, Delhi NCR", "Faridabad, Delhi NCR", "New Delhi", "Bangalore", "Hyderabad", "Pune", "Remote"]
STARTUPS = ["Razorpay", "Zomato", "Swiggy", "Paytm", "Flipkart", "Cred", "Urban Company", "Nykaa", "Meesho", "Groww"]
ENTERPRISES = ["TCS", "Infosys", "Wipro", "HCL", "Accenture", "Capgemini", "IBM", "Cognizant", "Tech Mahindra", "LTIMindtree"]

FIRST = ["Aarav", "Priya", "Rohan", "Sneha", "Vikram", "Ananya", "Karan", "Neha", "Arjun", "Divya", "Rahul", "Meera", "Aditya", "Pooja", "Nikhil", "Isha", "Siddharth", "Kavya", "Amit", "Ritika"]
LAST = ["Sharma", "Verma", "Gupta", "Iyer", "Reddy", "Nair", "Mehta", "Kumar", "Singh", "Patel", "Joshi", "Malhotra", "Chopra", "Bansal", "Agarwal", "Kapoor"]
UNIVERSITIES = ["Delhi Technological University", "IIT Delhi", "BITS Pilani", "NIT Trichy", "VIT Vellore"]


def _phone() -> str:
    return f"+91 98{random.randint(10000000, 99999999)}"


def _email(name: str) -> str:
    first = name.split()[0].lower()
    return f"{first}.{random.randint(100, 999)}@gmail.com"


def build_resume(skill_key: str, name: str, location: str, company_type: str, years: int) -> str:
    skills = SKILL_SETS[skill_key]
    title = TITLES[skill_key]
    company = (STARTUPS if company_type == "startup" else ENTERPRISES)[random.randrange(len(STARTUPS))]
    grad_year = 2024 - years - 4

    lines = [
        name,
        f"{_email(name)} | {_phone()}",
        location,
        "",
        title,
        f"Experienced {title} with {years}+ years of experience building and shipping software.",
        "",
        "SKILLS",
        ", ".join(skills),
        "",
        "EXPERIENCE",
        f"{title}, {company} ({location}) — {2024 - years} to Present",
        f"- Built and shipped production features using {', '.join(skills[:4])}.",
        f"- Collaborated in an agile team, writing clean, tested code.",
    ]
    if company_type == "startup":
        lines.append("- Worked in a fast-paced, early-stage startup environment.")
    else:
        lines.append("- Worked on large enterprise systems serving millions of users.")
    lines += [
        "",
        "EDUCATION",
        f"B.Tech, {random.choice(UNIVERSITIES)}, {grad_year}",
        "",
    ]
    return "\n".join(lines)


def generate_resumes(unique: int = 40, duplicate_personas: int = 4) -> list[dict]:
    resumes: list[dict] = []

    # unique candidates
    for _ in range(unique):
        skill_key = random.choice(list(SKILL_SETS.keys()))
        name = f"{random.choice(FIRST)} {random.choice(LAST)}"
        location = random.choice(LOCATIONS)
        company_type = random.choice(["startup", "enterprise", "enterprise"])
        years = random.randint(1, 12)
        resumes.append({"name": name, "text": build_resume(skill_key, name, location, company_type, years)})

    # duplicate personas (2 variants each -> different email/phone, same name + skills)
    for _ in range(duplicate_personas):
        skill_key = random.choice(list(SKILL_SETS.keys()))
        name = f"{random.choice(FIRST)} {random.choice(LAST)}"
        location = random.choice(LOCATIONS)
        company_type = "startup"
        years = random.randint(3, 8)
        resumes.append({"name": name, "text": build_resume(skill_key, name, location, company_type, years)})
        resumes.append({"name": name, "text": build_resume(skill_key, name, location, company_type, years)})

    return resumes
