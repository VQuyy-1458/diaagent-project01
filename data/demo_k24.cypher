MATCH path = (head:P1Concept)-[r:KNOWLEDGE_LINK]->(tail:P1Concept)
             -[:SUPPORTED_BY]->(p:P1Passage)-[:FROM_SOURCE]->(s:P1Source)
WHERE p.id = 'K24' AND r.evidence_id = p.id
RETURN path, p.page AS page, s.url AS source, p.excerpt AS excerpt;
