import uuid
from datetime import datetime
from sqlalchemy.orm import Session
from app.database import SessionLocal, engine, Base
from app.organization.models import Organization, Department, Team, Agent, Role
from app.llm.models import LLMProvider, LLMModel, ProviderType
from app.budget.models import CompanyBudget

def seed_all():
    db = SessionLocal()
    try:
        # 1. LLM Provider
        if not db.query(LLMProvider).first():
            provider = LLMProvider(
                name="Primary OpenAI",
                provider_type=ProviderType.openai,
                encrypted_api_key="sk-...",
                is_enabled=True
            )
            db.add(provider)
            db.flush()
            
            model = LLMModel(
                provider_id=provider.id,
                model_name="gpt-4o",
                display_name="GPT-4o",
                is_default=True
            )
            db.add(model)
            print("Added LLM Provider and Model")

        # 2. Organization
        org = db.query(Organization).filter(Organization.name == "10KK AI Corp").first()
        if not org:
            org = Organization(
                name="10KK AI Corp",
                mission="Empower humanity with autonomous AI enterprise operating system."
            )
            db.add(org)
            db.flush()
            print(f"Added Organization: {org.name}")
        
        # 3. LLM Model (Needed for Agents)
        llm_model = db.query(LLMModel).first()

        # 4. Roles
        roles_to_create = ["Software Engineer", "Cyber Security Analyst", "QA Engineer"]
        role_objs = {}
        for rname in roles_to_create:
            role = db.query(Role).filter(Role.name == rname).first()
            if not role:
                role = Role(name=rname, organization_id=org.id, description=f"The role of {rname}")
                db.add(role)
                db.flush()
                print(f"Added Role: {rname}")
            role_objs[rname] = role

        # 5. Budget
        if not db.query(CompanyBudget).filter(CompanyBudget.organization_id == org.id).first():
            budget = CompanyBudget(
                organization_id=org.id,
                weekly_token_limit=10000000, # 10M tokens
                emergency_reserve_tokens=1000000
            )
            db.add(budget)
            print("Added Company Budget")

        # 6. Departments
        depts = ["Engineering", "Security", "Growth", "QA"]
        dept_objs = {}
        for dname in depts:
            dept = db.query(Department).filter(Department.name == dname).first()
            if not dept:
                dept = Department(name=dname, organization_id=org.id)
                db.add(dept)
                db.flush()
                print(f"Added Department: {dname}")
            dept_objs[dname] = dept

        # 7. Teams
        from app.organization.models import TeamType
        team_data = [
            ("Core Dev", "Engineering", TeamType.operations),
            ("Red Team", "Security", TeamType.cyber),
            ("Growth Hacking", "Growth", TeamType.operations),
            ("Automation QA", "QA", TeamType.qa)
        ]
        team_objs = {}
        for tname, dname, ttype in team_data:
            team = db.query(Team).filter(Team.name == tname).first()
            if not team:
                team = Team(name=tname, department_id=dept_objs[dname].id, team_type=ttype)
                db.add(team)
                db.flush()
                print(f"Added Team: {tname}")
            team_objs[tname] = team

        # 8. Agents
        agents = [
            ("Lead Developer", "Core Dev", "Software Engineer", "Expert coder and architect."),
            ("Security Auditor", "Red Team", "Cyber Security Analyst", "Expert in finding vulnerabilities."),
            ("QA Automator", "Automation QA", "QA Engineer", "Expert in Playwright and testing.")
        ]
        for aname, tname, rname, desc in agents:
            agent = db.query(Agent).filter(Agent.name == aname).first()
            if not agent:
                agent = Agent(
                    name=aname,
                    team_id=team_objs[tname].id,
                    role_id=role_objs[rname].id,
                    model_id=llm_model.id,
                    initial_prompt=desc
                )
                db.add(agent)
                print(f"Added Agent: {aname}")

        db.commit()
        print("Seed completed successfully!")
    except Exception as e:
        db.rollback()
        print(f"Seed failed: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_all()
