"""Import the delivered Cypher script and read the current graph through the shared adapter."""
import os
from pathlib import Path
from agents import graph

def statements(text):
    result = []
    current = []
    quote = None
    escaped = False
    for line in text.splitlines():
        if line.lstrip().startswith("//"):
            continue
        for char in line + "\n":
            if escaped:
                escaped = False
            elif quote and char == "\\":
                escaped = True
            elif char in ("\"", "'", "`"):
                if quote == char:
                    quote = None
                elif not quote:
                    quote = char
            if char == ";" and not quote:
                result.append("".join(current).strip())
                current = []
            else:
                current.append(char)
    if "".join(current).strip():
        result.append("".join(current).strip())
    return result

def load_graph(use_neo4j=True):
    if use_neo4j and os.getenv("NEO4J_URI"):
        from neo4j import GraphDatabase
        auth = (os.getenv("NEO4J_USER", "neo4j"), os.environ["NEO4J_PASSWORD"]) if os.getenv("NEO4J_PASSWORD") else None
        with GraphDatabase.driver(os.environ["NEO4J_URI"], auth=auth, connection_timeout=5) as driver:
            script = Path(__file__).resolve().parent / "data/DB_diabet.cypher"
            for query in statements(script.read_text(encoding="utf8")):
                driver.execute_query(query, database_=os.getenv("NEO4J_DATABASE", "neo4j"))
    return graph(use_neo4j=use_neo4j)


def open_driver():
    from neo4j import GraphDatabase
    auth = (os.getenv("NEO4J_USER", "neo4j"), os.environ["NEO4J_PASSWORD"]) if os.getenv("NEO4J_PASSWORD") else None
    return GraphDatabase.driver(os.environ["NEO4J_URI"], auth=auth, connection_timeout=3,
                                max_transaction_retry_time=2)


def question_paths(driver, normalized, candidates, active):
    """Return actual graph paths for matched aliases and lexical candidates."""
    rows, _, _ = driver.execute_query("""
        MATCH (h:P1Concept)-[r:KNOWLEDGE_LINK]->(t:P1Concept)
              -[:SUPPORTED_BY]->(p:P1Passage)-[:FROM_SOURCE]->(s:P1Source)
        WHERE r.evidence_id=p.id AND s.url=$active[p.id]
        WITH h,r,t,p,s, [a IN r.aliases WHERE $question CONTAINS (' '+a+' ')] AS matches
        WHERE p.id IN $ids OR size(matches)>0
        RETURN p.id AS id, [h.name,r.kind,t.name] AS path, s.url AS url,
               p.page AS page, p.excerpt AS excerpt, p.section AS section,
               reduce(m=0,a IN matches | CASE WHEN size(a)>m THEN size(a) ELSE m END) AS strength
        ORDER BY strength DESC, id
    """, question=" "+normalized+" ", ids=list(candidates), active=active,
         database_=os.getenv("NEO4J_DATABASE", "neo4j"))
    return {r["id"]:dict(r) for r in rows}
